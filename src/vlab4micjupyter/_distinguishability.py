"""
_distinguishability
-------------------

Logic behind the distinguishability widgets, kept apart from the widgets so it
can be used and tested without a notebook front end.

A Comparison holds two candidate structures for one experiment. The probes,
virtual sample and imaging methods of the experiment are shared: only the
structure changes. For each structure, independent realisations are simulated
with ExperimentParametrisation.run_replicates, and the two sets of images are
scored with vlab4mic.analysis.distinguishability (cross-validated ROC AUC with
bootstrap interval, permutation p-value and null control).
"""

import copy
import os
import tempfile
import urllib.request

import numpy as np
import pandas as pd

FEATURES = ["aspect ratio + brightness", "shape", "whitened", "aspect ratio", "brightness"]

# parameter name shown in the widgets -> what it changes
SWEEP_PARAMETERS = [
    "labelling efficiency",
    "structural integrity",
    "probe tilt (degrees)",
    "maximum particle tilt (degrees)",
    "SMLM lateral precision (nm)",
]

MODELS_DIRECTORY = os.path.join(tempfile.gettempdir(), "vlab4mic_models")


def feature_function(name):
    """Feature argument of vlab4mic distinguishability for a name in FEATURES."""
    if name == "aspect ratio + brightness":
        from vlab4mic.analysis.distinguishability import (
            aspect_ratio_features,
            brightness_features,
        )

        def aspect_ratio_and_brightness(image):
            return np.r_[aspect_ratio_features(image), brightness_features(image)]

        return aspect_ratio_and_brightness
    return {"shape": "shape", "whitened": "whitened", "aspect ratio": "aspect_ratio",
            "brightness": "brightness"}[name]


def resolve_source(source, directory=MODELS_DIRECTORY):
    """
    Structure ID and file path for a structure source.

    Parameters
    ----------
    source : str
        A URL of a PDB/CIF file (downloaded once into directory), a path to a
        local PDB/CIF file, or a PDB ID.

    Returns
    -------
    tuple
        (structure_id, structure_path); structure_path is None for a PDB ID.
    """
    source = source.strip()
    if source.startswith(("http://", "https://")):
        os.makedirs(directory, exist_ok=True)
        path = os.path.join(directory, os.path.basename(source.split("?")[0]))
        if not os.path.exists(path):
            urllib.request.urlretrieve(source, path)
        source = path
    if os.path.exists(source):
        return os.path.splitext(os.path.basename(source))[0], source
    return source, None


class Comparison:
    """
    Two candidate structures imaged with the settings of one experiment.

    Parameters
    ----------
    experiment : ExperimentParametrisation
        The experiment whose probes, virtual sample and imaging methods are
        used for both structures.
    """

    def __init__(self, experiment):
        self.experiment = experiment
        self.structures = {}  # name -> dict(source, structure_id, structure_path, structure)
        self.replicates = {}  # name -> run_replicates output
        self.score_table = None
        self.scores = {}
        self.sweep_table = None

    # ------------------------------------------------------------ structures
    @property
    def names(self):
        return list(self.structures)

    def set_structures(self, name_a, source_a, name_b, source_b):
        """Load both structures; structure A stays loaded in the experiment."""
        if name_a == name_b:
            raise ValueError("Give the two structures different names.")
        loaded = {}
        for name, source in ((name_b, source_b), (name_a, source_a)):
            structure_id, path = resolve_source(source)
            self.experiment.select_structure(
                structure_id=structure_id, structure_path=path, build=True
            )
            if self.experiment.structure is None:
                raise ValueError(f"Could not load structure {name} from {source!r}.")
            loaded[name] = dict(source=source, structure_id=structure_id,
                                structure_path=path, structure=self.experiment.structure)
        self.structures = {name_a: loaded[name_a], name_b: loaded[name_b]}
        self.replicates, self.scores, self.score_table, self.sweep_table = {}, {}, None, None

    def use(self, name):
        """
        Make a structure the experiment's structure and label it.

        The probe normal settings of the current structure (see
        set_structure_normal_params) are carried over.
        """
        experiment = self.experiment
        entry = self.structures[name]
        normals = None
        if getattr(experiment, "structure", None) is not None:
            normals = copy.deepcopy(experiment.structure.normals_params)
        experiment.structure_id = entry["structure_id"]
        experiment.structure_path = entry["structure_path"]
        if entry["structure_path"] is not None:
            experiment.structure_format = entry["structure_path"].split(".")[-1].upper()
        experiment.structure = entry["structure"]
        experiment.objects_created["structure"] = True
        if normals is not None:
            experiment.structure.normals_params.update(normals)
        if not experiment.probe_parameters:
            raise ValueError("Add a probe first (Step 2).")
        experiment.build(modules=["particle"])
        if not experiment.generators_status("particle"):
            raise ValueError(f"Structure {name} could not be labelled with the selected probe: "
                             "does it contain the probe target?")

    def modalities(self):
        return list(self.experiment.imaging_modalities)

    # ------------------------------------------------------------ simulation
    def _check_ready(self):
        if len(self.structures) != 2:
            raise ValueError("Select the two structures first (Step 1).")
        if getattr(self.experiment, "imager", None) is None or not self.modalities():
            raise ValueError("Select the imaging methods first (Step 4).")

    def set_seed(self, random_seed):
        """Make the following realisations reproducible (None: not reproducible)."""
        self.experiment.random_seed = random_seed
        self.experiment._seed_generator = None
        if random_seed is not None:
            np.random.seed(random_seed)

    def simulate(self, n_replicates, progress=None):
        """
        Independent realisations of both structures.

        Parameters
        ----------
        n_replicates : int
            Realisations per structure.
        progress : callable, optional
            Called with a message before each structure.

        Returns
        -------
        dict
            {structure name: run_replicates output}
        """
        self._check_ready()
        replicates = {}
        try:
            for name in self.names:
                if progress:
                    progress(f"Simulating {n_replicates} realisations of {name}...")
                self.use(name)
                replicates[name] = self.experiment.run_replicates(int(n_replicates), modality="All")
        finally:
            self.use(self.names[0])
        self.replicates = replicates
        return replicates

    # ------------------------------------------------------------ scoring
    def score(self, features="aspect ratio + brightness", n_permutations=200,
              random_state=None, replicates=None):
        """
        Distinguishability of the two structures in every imaging method.

        Returns
        -------
        pandas.DataFrame
            One row per imaging method: AUC with its 95% bootstrap interval,
            permutation p-value, null-control AUC, accuracy and numbers of
            realisations.
        dict
            Full output of vlab4mic distinguishability per imaging method.
        """
        from vlab4mic.analysis.distinguishability import (
            distinguishability,
            images_from_replicates,
        )

        replicates = self.replicates if replicates is None else replicates
        if len(replicates) != 2:
            raise ValueError("Simulate the realisations first (Step 7).")
        name_a, name_b = self.names
        rows, scores = [], {}
        for modality in self.modalities():
            s = distinguishability(
                images_from_replicates(replicates[name_a], modality),
                images_from_replicates(replicates[name_b], modality),
                features=feature_function(features),
                n_permutations=int(n_permutations),
                random_state=random_state,
            )
            scores[modality] = s
            rows.append(dict(method=modality, AUC=s["auc"], AUC_low=s["auc_interval"][0],
                             AUC_high=s["auc_interval"][1], p_value=s["p_value"],
                             null_AUC=s["null_auc"], accuracy=s["accuracy"],
                             n_A=s["n_a"], n_B=s["n_b"]))
        table = pd.DataFrame(rows)
        if replicates is self.replicates:
            self.score_table, self.scores = table, scores
        return table, scores

    # ------------------------------------------------------------ sweep
    def _snapshot(self):
        experiment = self.experiment
        return dict(
            probes=copy.deepcopy(experiment.probe_parameters),
            integrity=copy.deepcopy(experiment.structural_integrity_eps),
            sample=copy.deepcopy(experiment.virtualsample_params),
            smlm=copy.deepcopy(experiment.imaging_modalities.get("SMLM")),
        )

    def _restore(self, snapshot):
        experiment = self.experiment
        experiment.probe_parameters = snapshot["probes"]
        experiment.structural_integrity_eps = snapshot["integrity"]
        experiment.virtualsample_params = snapshot["sample"]
        if snapshot["smlm"] is not None:
            experiment.imaging_modalities["SMLM"] = snapshot["smlm"]
            experiment.imager.set_imaging_modality(**snapshot["smlm"])

    def _apply(self, parameter, value, small_cluster=None, large_cluster=None):
        experiment = self.experiment
        if parameter == "labelling efficiency":
            for probe in experiment.probe_parameters.values():
                probe["labelling_efficiency"] = float(value)
        elif parameter == "structural integrity":
            experiment.set_structural_integrity(
                structural_integrity=float(value),
                structural_integrity_small_cluster=small_cluster,
                structural_integrity_large_cluster=large_cluster,
            )
        elif parameter == "probe tilt (degrees)":
            for probe in experiment.probe_parameters.values():
                probe["tilt_theta"] = float(value)
        elif parameter == "maximum particle tilt (degrees)":
            experiment.set_virtualsample_params(random_orientations=False,
                                                orientation_tilt_max=float(value))
        elif parameter == "SMLM lateral precision (nm)":
            if "SMLM" not in experiment.imaging_modalities:
                raise ValueError("SMLM is not one of the selected imaging methods.")
            experiment.update_modality("SMLM", precision_model="fixed",
                                       lateral_precision=float(value))
        else:
            raise ValueError(f"Unknown sweep parameter {parameter!r}")

    def sweep(self, parameter, values, n_replicates, features="aspect ratio + brightness",
              n_permutations=200, random_state=None, small_cluster=None,
              large_cluster=None, progress=None):
        """
        Distinguishability at every value of one parameter.

        All other settings are kept; the experiment is restored afterwards.

        Returns
        -------
        pandas.DataFrame
            The score table of every value, with a column for the parameter.
        """
        self._check_ready()
        snapshot = self._snapshot()
        tables = []
        try:
            for value in values:
                if progress:
                    progress(f"{parameter} = {value}")
                self._apply(parameter, value, small_cluster, large_cluster)
                replicates = {}
                for name in self.names:
                    self.use(name)
                    replicates[name] = self.experiment.run_replicates(int(n_replicates), modality="All")
                table, _ = self.score(features, n_permutations, random_state, replicates=replicates)
                table.insert(0, parameter, value)
                tables.append(table)
        finally:
            self._restore(snapshot)
            self.use(self.names[0])
        self.sweep_table = pd.concat(tables, ignore_index=True)
        return self.sweep_table


# ---------------------------------------------------------------- new imaging options
def set_probe_orientation(experiment, tilt_deg=0.0, normal_mode="scaling", n_neighbours=10):
    """Mean probe tilt for every probe, and how normals are computed; relabels the structure."""
    if getattr(experiment, "structure", None) is None:
        raise ValueError("Select a structure first.")
    if not experiment.probe_parameters:
        raise ValueError("Add a probe first.")
    for probe in experiment.probe_parameters.values():
        probe["tilt_theta"] = float(tilt_deg) if tilt_deg else None
    experiment.set_structure_normal_params(mode=normal_mode, n_neighbours=int(n_neighbours))
    experiment.build(modules=["particle"])


def set_sample_geometry(experiment, geometry, max_tilt_deg=10.0, position_jitter_nm=0.0):
    """
    Orientation and position of the particles in the virtual sample.

    geometry: "coverslip" (axis along z, random tilt up to max_tilt_deg and
    random in-plane rotation), "uniform" (uniform random orientations) or
    "keep" (orientations as set in the sample step).
    """
    params = {}
    if geometry == "coverslip":
        params.update(random_orientations=False, random_rotations=True,
                      orientation_tilt_max=float(max_tilt_deg),
                      sample_inital_orientation=[0, 0, 1])
    elif geometry == "uniform":
        params.update(random_orientations=True, random_rotations=True)
        experiment.virtualsample_params.pop("orientation_tilt_max", None)
    experiment.set_virtualsample_params(position_jitter_nm=float(position_jitter_nm) or None, **params)
    if not position_jitter_nm:
        experiment.virtualsample_params["position_jitter_nm"] = None


def set_smlm_precision(experiment, model="fixed", lateral_nm=5.0, axial_nm=5.0, photons=1000):
    """SMLM localisation precision: fixed, or photon-limited from the photons per localisation."""
    if "SMLM" not in experiment.imaging_modalities:
        raise ValueError("SMLM is not one of the selected imaging methods.")
    if model == "photon_limited":
        experiment.update_modality("SMLM", precision_model="photon_limited")
        fluorophore = list(experiment.imager.fluorophore_params)[0]
        photons_per_second = experiment.imager.fluorophore_params[fluorophore]["photons_per_second"]
        acquisition = experiment.selected_mods.get("SMLM") or {}
        experiment.set_modality_acq(
            "SMLM", exp_time=float(photons) / photons_per_second,
            noise=acquisition.get("noise", True), nframes=acquisition.get("nframes", 1),
            channels=acquisition.get("channels", ["ch0"]))
    else:
        experiment.update_modality("SMLM", precision_model="fixed",
                                   lateral_precision=float(lateral_nm),
                                   axial_precision=float(axial_nm))


def localisation_precision(experiment):
    """Current lateral and axial SMLM precision in nm (photon-limited: computed)."""
    emitters = experiment.imaging_modalities["SMLM"]["emitters"]
    if emitters.get("precision_model") != "photon_limited":
        return emitters.get("lateral_precision"), emitters.get("axial_precision")
    from vlab4mic.utils.transform.points_transforms import photon_limited_lateral_precision

    fluorophore = list(experiment.imager.fluorophore_params)[0]
    photons_per_second = experiment.imager.fluorophore_params[fluorophore]["photons_per_second"]
    photons = photons_per_second * experiment.selected_mods["SMLM"]["exp_time"]
    lateral = photon_limited_lateral_precision(
        photons, emitters.get("detection_psf_sigma_nm", 100), emitters.get("camera_pixelsize_nm", 100),
        emitters.get("background_photons", 10), emitters.get("excess_noise_factor", 1))
    return lateral, lateral * emitters.get("axial_precision_ratio", 2.5)


POINT_SCANNING = ["Confocal", "AiryScan", "STED"]


def set_scanning(experiment, modality, scanning, dwell_time_us=None):
    """Point scanning for one modality; with it, the exposure time is the pixel dwell time."""
    experiment.update_modality(modality, scanning=bool(scanning))
    if scanning and dwell_time_us:
        acquisition = experiment.selected_mods.get(modality) or {}
        experiment.set_modality_acq(
            modality, exp_time=float(dwell_time_us) * 1e-6,
            noise=acquisition.get("noise", True), nframes=acquisition.get("nframes", 1),
            channels=acquisition.get("channels", ["ch0"]))


def frame_series(experiment, modality, fluorophore, rate, n_frames):
    """
    Set a photobleaching rate and simulate a noiseless frame series.

    The acquisition settings of the modality are restored afterwards; the
    photobleaching rate is kept.

    Returns
    -------
    numpy.ndarray
        The frame series (frames, y, x).
    """
    experiment.set_photobleaching_rate(fluorophore, float(rate))
    previous = copy.deepcopy(experiment.selected_mods.get(modality))
    try:
        acquisition = previous or {}
        experiment.set_modality_acq(modality, exp_time=acquisition.get("exp_time", 0.001),
                                    noise=False, nframes=int(n_frames),
                                    channels=acquisition.get("channels", ["ch0"]))
        images, _ = experiment.run_simulation(modality=modality)
    finally:
        if previous is not None:
            experiment.selected_mods[modality] = previous
    return np.asarray(images[modality]["ch0"], dtype=float)
