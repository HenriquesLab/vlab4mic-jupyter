"""
distinguishability_widgets
--------------------------

Widgets to measure how well an imaging experiment tells two candidate
structures apart (structural distinguishability), and to use the simulation
options added in VLab4Mic 1.1.

Use with one ExperimentParametrisation and one Comparison:

    from vlab4mic import experiments
    from vlab4micjupyter import experiment_widgets, distinguishability_widgets as dw
    my_experiment = experiments.ExperimentParametrisation()
    comparison = dw.Comparison(my_experiment)
    dw.select_structures_widget(comparison).show()
    experiment_widgets.select_probe_widget(my_experiment).show()
    dw.probe_orientation_widget(my_experiment).show()
    ...
    dw.replicates_widget(comparison).show()
    dw.score_widget(comparison).show()

Functions
---------

- select_structures_widget(comparison): the two structures to compare.
- probe_orientation_widget(experiment): mean probe tilt and probe normals.
- labelled_structures_widget(comparison): both structures labelled with the
  current probe, side by side.
- sample_geometry_widget(experiment): particles on the coverslip with a random
  tilt, or uniform orientations; random position jitter.
- imaging_options_widget(experiment): photon-limited SMLM precision and pixel
  dwell time for point-scanning methods.
- photobleaching_widget(experiment): photobleaching rate and a frame series.
- replicates_widget(comparison): independent realisations of both structures.
- score_widget(comparison): distinguishability score of every imaging method.
- sweep_widget(comparison): distinguishability across values of one parameter.
- export_positions_widget(experiment): emitter and localisation tables as
  ThunderSTORM-style CSV files.
"""

import os
import shutil
import sys

import ipywidgets as widgets
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from ezinput import EZInput
from IPython.display import display
from IPython.utils import io

from . import _distinguishability as core
from ._distinguishability import Comparison  # noqa: F401  (public)
from ._experiment_parameters import (
    loding_icon,
    select_colour,
    select_icon,
    update_colour,
    update_icon,
)

IN_COLAB = "google.colab" in sys.modules

CLATHRIN_DOME = "https://zenodo.org/records/20719843/files/Dome_model_v2.0.cif"
CLATHRIN_FLAT = "https://zenodo.org/records/20719843/files/Flat_lattice_model_v2.0.cif"


# ---------------------------------------------------------------- helpers
def _action(gui, tag, description, func, icon=select_icon, colour=select_colour,
            output="output", quiet=True):
    """A button that runs func, showing its printed output and errors in gui[output]."""
    button = widgets.Button(description=description, icon=icon,
                            style={"button_color": colour}, layout=widgets.Layout(width="50%"))

    def on_click(_):
        button.icon, button.disabled = loding_icon, True
        gui[output].clear_output()
        with gui[output]:
            try:
                func()
            except Exception as error:  # show the reason in the widget, not a traceback
                print(f"⚠️ {error}")
        button.icon, button.disabled = icon, False

    button.on_click(on_click)
    gui.elements[tag] = button
    return button


def _status(gui, tag, text):
    gui.add_HTML(tag, text, style=dict(font_weight="bold", font_size="15px"))


def _quiet(func, *args, **kwargs):
    """Run a simulation function without its build messages."""
    with io.capture_output():
        return func(*args, **kwargs)


def _parse_values(text):
    return [float(v) for v in text.replace(";", ",").split(",") if v.strip()]


def _image(result, modality):
    image = np.asarray(result["images"][modality]["ch0"])
    return image.sum(axis=0) if image.ndim == 3 else image


# ---------------------------------------------------------------- structures
def select_structures_widget(comparison):
    """
    Widget to select the two candidate structures.

    Each structure is given by a URL of a PDB/CIF file, a path to a local
    file or a PDB ID. Structure A becomes the structure of the experiment,
    so the probe step that follows uses it.

    Parameters
    ----------
    comparison : Comparison

    Returns
    -------
    EZInput
    """
    gui = EZInput("Distinguishability_structures", width="60%")

    def current():
        if len(comparison.structures) == 2:
            a, b = comparison.names
            return f"Structures selected: A = {a}, B = {b}"
        return "Structures selected: none yet"

    _status(gui, "Current_structures", current())
    gui.add_HTML("about", "Give each structure a name, and a URL of a PDB/CIF file, "
                 "a path to a local file or a PDB ID (e.g. 7R5K).")
    gui.add_text("name_A", "Structure A name:", value="dome", remember_value=False)
    gui.add_text("source_A", "Structure A model:", value=CLATHRIN_DOME, remember_value=False)
    gui.add_text("name_B", "Structure B name:", value="flat", remember_value=False)
    gui.add_text("source_B", "Structure B model:", value=CLATHRIN_FLAT, remember_value=False)
    for tag in ("source_A", "source_B"):
        gui[tag].layout = widgets.Layout(width="95%")
    gui.add_label(None, "Note: loading time depends on the size of the structures")

    def select():
        print("Loading the two structures...")
        _quiet(comparison.set_structures, gui["name_A"].value.strip(), gui["source_A"].value,
               gui["name_B"].value.strip(), gui["source_B"].value)
        gui["Current_structures"].value = current()
        a, b = comparison.names
        print(f"✅ Loaded {a} and {b}. {a} is now the structure of the experiment.")

    _action(gui, "select_structures", "Select structures", select)
    gui.add_output("output")
    return gui


# ---------------------------------------------------------------- new simulation options
def probe_orientation_widget(experiment):
    """
    Widget to set the mean probe tilt and how probe normals are computed.

    Run it after the probe has been added. It applies to every probe and
    labels the structure again.
    """
    gui = EZInput("Probe_orientation", width="60%")
    gui.add_float_slider("tilt", "Mean probe tilt from the normal (°):", min=0, max=90,
                         value=0, step=5, remember_value=False)
    gui.add_dropdown("normal_mode", ["scaling", "local_plane"],
                     "Probe normals:", value="scaling", remember_value=False)
    gui.add_bounded_int_text("n_neighbours", "Neighbouring epitopes per plane:", vmin=3,
                             vmax=100, value=10, remember_value=False)
    gui.add_HTML("help", "<i>scaling</i>: from the centre of the structure, for convex shapes. "
                 "<i>local_plane</i>: from a plane fitted to neighbouring epitopes, "
                 "correct on flat or gently curved surfaces.")

    def apply():
        _quiet(core.set_probe_orientation, experiment, gui["tilt"].value,
               gui["normal_mode"].value, gui["n_neighbours"].value)
        print(f"✅ Probe tilt {gui['tilt'].value:g}°, {gui['normal_mode'].value} normals. "
              "Structure labelled again.")

    _action(gui, "apply", "Set probe orientation", apply, icon=update_icon, colour=update_colour)
    gui.add_output("output")
    return gui


def labelled_structures_widget(comparison):
    """
    Widget to show both structures labelled with the current probe.

    Run it after the probe (and its orientation) has been set. Each click
    draws a new labelling of each structure; structure A is left as the
    structure of the experiment.
    """
    gui = EZInput("Labelled_structures", width="60%")
    gui.add_int_slider("emitter_plotsize", "Emitter size", min=0, max=30, value=1,
                       remember_value=False)
    gui.add_int_slider("source_plotsize", "Epitope size", min=0, max=30, value=1,
                       remember_value=False)
    gui.add_int_slider("hview", "Horizontal view", min=-90, max=90, value=0,
                       remember_value=False)
    gui.add_int_slider("vview", "Vertical view", min=-90, max=90, value=30,
                       remember_value=False)

    def show():
        if len(comparison.structures) != 2:
            raise ValueError("Select the two structures first (Step 1).")
        fig = plt.figure(figsize=(10, 5))
        try:
            for k, name in enumerate(comparison.names):
                _quiet(comparison.use, name)
                ax = fig.add_subplot(1, 2, k + 1, projection="3d")
                comparison.experiment.particle.gen_axis_plot(
                    axis_object=ax, with_sources=True, axesoff=True,
                    emitter_plotsize=gui["emitter_plotsize"].value,
                    source_plotsize=gui["source_plotsize"].value,
                    view_init=[gui["vview"].value, gui["hview"].value, 0])
                ax.set_title(f"{'AB'[k]}: {name}")
        finally:
            _quiet(comparison.use, comparison.names[0])
        plt.show()

    _action(gui, "show", "Show both labelled structures", show)
    gui.add_output("output")
    return gui


def sample_geometry_widget(experiment):
    """
    Widget to set how particles sit in the virtual sample.

    Run it after the virtual sample step: that step resets these settings.
    """
    gui = EZInput("Sample_geometry", width="60%")
    options = {"On the coverslip, with a random tilt": "coverslip",
               "Uniform random orientations": "uniform",
               "As set in the sample step": "keep"}
    gui.add_dropdown("geometry", list(options), "Particle orientation:",
                     value="On the coverslip, with a random tilt", remember_value=False)
    gui.add_float_slider("max_tilt", "Maximum tilt (°):", min=0, max=90, value=10, step=5,
                         remember_value=False)
    gui.add_bounded_int_text("jitter", "Random position jitter (nm):", vmin=0, vmax=10000,
                             value=100, remember_value=False)

    def apply():
        core.set_sample_geometry(experiment, options[gui["geometry"].value],
                                 gui["max_tilt"].value, gui["jitter"].value)
        params = experiment.virtualsample_params
        print("✅ Virtual sample: random_orientations={}, random_rotations={}, "
              "orientation_tilt_max={}, position_jitter_nm={}".format(
                  params.get("random_orientations"), params.get("random_rotations"),
                  params.get("orientation_tilt_max"), params.get("position_jitter_nm")))

    _action(gui, "apply", "Set sample geometry", apply, icon=update_icon, colour=update_colour)
    gui.add_output("output")
    return gui


def imaging_options_widget(experiment):
    """
    Widget for photon-limited SMLM precision and point scanning.

    Run it after the acquisition parameters step: that step resets the
    exposure times set here.
    """
    gui = EZInput("Imaging_options", width="60%")
    gui.add_HTML("smlm_header", "<b>SMLM localisation precision</b>")
    gui.add_dropdown("precision_model", ["fixed", "photon_limited"], "Precision model:",
                     value="fixed", remember_value=False)
    gui.add_bounded_float_text("lateral", "Fixed lateral precision (nm):", vmin=0.1, vmax=100,
                               value=5, remember_value=False)
    gui.add_bounded_float_text("axial", "Fixed axial precision (nm):", vmin=0.1, vmax=200,
                               value=5, remember_value=False)
    gui.add_bounded_int_text("photons", "Photons per localisation:", vmin=10, vmax=1000000,
                             value=1000, remember_value=False)
    gui.add_HTML("scanning_header", "<b>Point scanning (Confocal, AiryScan, STED)</b>")
    gui.add_check("scanning", "Exposure time is the pixel dwell time", value=False,
                  remember_value=False)
    gui.add_bounded_float_text("dwell", "Pixel dwell time (µs):", vmin=0.01, vmax=10000,
                               value=3, remember_value=False)

    def apply():
        modalities = list(experiment.imaging_modalities)
        if "SMLM" in modalities:
            core.set_smlm_precision(experiment, gui["precision_model"].value,
                                    gui["lateral"].value, gui["axial"].value, gui["photons"].value)
            lateral, axial = core.localisation_precision(experiment)
            print(f"✅ SMLM: {gui['precision_model'].value} precision, "
                  f"lateral {lateral:.1f} nm, axial {axial:.1f} nm")
        scanned = [m for m in modalities if m in core.POINT_SCANNING]
        for modality in scanned:
            core.set_scanning(experiment, modality, gui["scanning"].value, gui["dwell"].value)
        if scanned:
            state = (f"on, dwell time {gui['dwell'].value:g} µs" if gui["scanning"].value else "off")
            print(f"✅ Point scanning {state}: {', '.join(scanned)}")
        if "SMLM" not in modalities and not scanned:
            print("No SMLM or point-scanning method selected.")

    _action(gui, "apply", "Set imaging options", apply, icon=update_icon, colour=update_colour)
    gui.add_output("output")
    return gui


def photobleaching_widget(experiment):
    """
    Widget to set a photobleaching rate and preview its effect on a frame series.

    The rate is kept for the following simulations; the preview does not
    change the acquisition settings.
    """
    gui = EZInput("Photobleaching", width="60%")
    fluorophores = sorted(getattr(experiment.imager, "fluorophore_params", {}) or ["AF647"])
    modalities = list(experiment.imaging_modalities) or ["STED"]
    gui.add_dropdown("fluorophore", fluorophores, "Fluorophore:", value=fluorophores[0],
                     remember_value=False)
    gui.add_bounded_float_text("rate", "Photobleaching rate per frame:", vmin=0, vmax=10,
                               value=0.1, step=0.01, remember_value=False)
    gui.add_dropdown("modality", modalities, "Preview with:", value=modalities[0],
                     remember_value=False)
    gui.add_bounded_int_text("frames", "Frames in the preview:", vmin=2, vmax=500, value=20,
                             remember_value=False)

    def apply():
        rate, modality = gui["rate"].value, gui["modality"].value
        stack = _quiet(core.frame_series, experiment, modality, gui["fluorophore"].value,
                       rate, gui["frames"].value)
        signal = stack.reshape(len(stack), -1).sum(axis=1)
        frames = np.arange(len(signal))
        fig, axes = plt.subplots(1, 2, figsize=(8, 3), gridspec_kw=dict(width_ratios=[2, 1.3]))
        axes[0].plot(frames, signal / signal[0], "o", label="simulated")
        axes[0].plot(frames, np.exp(-rate * frames), "--", c="grey", label="exp(−rate × frame)")
        axes[0].set_xlabel("Frame")
        axes[0].set_ylabel("Total intensity (frame 0 = 1)")
        axes[0].legend(frameon=False)
        middle = len(stack) // 2
        axes[1].imshow(np.hstack([stack[0], stack[middle], stack[-1]]), cmap="magma")
        axes[1].set_title(f"frames 0, {middle} and {len(stack) - 1}", fontsize=9)
        axes[1].axis("off")
        plt.tight_layout()
        plt.show()
        print(f"✅ Photobleaching rate of {gui['fluorophore'].value} set to {rate:g} per frame.")

    _action(gui, "apply", "Set rate and preview", apply, icon=update_icon, colour=update_colour)
    gui.add_output("output")
    return gui


# ---------------------------------------------------------------- distinguishability
def replicates_widget(comparison):
    """
    Widget to simulate independent realisations of both structures.

    Each realisation has its own labelling, structural integrity,
    orientation, position and noise. With a random seed, the realisations
    are reproducible.
    """
    gui = EZInput("Distinguishability_replicates", width="60%")
    gui.add_int_slider("n", "Realisations per structure:", min=4, max=200, value=30,
                       remember_value=False)
    gui.add_bounded_int_text("seed", "Random seed (0 = not reproducible):", vmin=0,
                             vmax=2**31 - 1, value=24, remember_value=False)
    gui.add_int_slider("examples", "Examples to show:", min=1, max=8, value=4,
                       remember_value=False)

    def run():
        comparison.set_seed(gui["seed"].value or None)
        _quiet(comparison.simulate, gui["n"].value)
        n_show = min(gui["examples"].value, gui["n"].value)
        modalities = comparison.modalities()
        rows = [(m, s) for m in modalities for s in comparison.names]
        fig, axes = plt.subplots(len(rows), n_show, figsize=(1.7 * n_show, 1.8 * len(rows)),
                                 squeeze=False)
        for r, (modality, name) in enumerate(rows):
            for k in range(n_show):
                axes[r, k].imshow(_image(comparison.replicates[name][k], modality), cmap="magma")
                axes[r, k].set_xticks([])
                axes[r, k].set_yticks([])
            axes[r, 0].set_ylabel(f"{modality}\n{name}", fontsize=9)
        plt.tight_layout()
        plt.show()
        print(f"✅ {gui['n'].value} realisations of each structure in {', '.join(modalities)}.")

    _action(gui, "run", "Simulate realisations", run)
    gui.add_output("output")
    return gui


def _plot_scores(comparison, scores):
    name_a, name_b = comparison.names
    modalities = list(scores)
    fig, axes = plt.subplots(1, len(modalities), figsize=(3.3 * len(modalities), 2.8), squeeze=False)
    bins = np.linspace(0, 1, 21)
    for ax, modality in zip(axes[0], modalities):
        s = scores[modality]
        ax.hist(s["scores"][s["labels"] == 0], bins, alpha=0.6, label=name_a)
        ax.hist(s["scores"][s["labels"] == 1], bins, alpha=0.6, label=name_b)
        low, high = s["auc_interval"]
        ax.set_title(f"{modality}: AUC {s['auc']:.2f} [{low:.2f}, {high:.2f}]", fontsize=10)
        ax.set_xlabel(f"Classifier score (probability of {name_b})", fontsize=9)
    axes[0, 0].set_ylabel("Realisations")
    axes[0, 0].legend(frameon=False, fontsize=8)
    plt.tight_layout()
    plt.show()


def score_widget(comparison):
    """
    Widget to compute the distinguishability score of every imaging method.

    Shows the AUC with its 95% bootstrap interval, the permutation p-value,
    the null-control AUC (two random halves of structure A, expected near
    0.5) and the classifier scores of every realisation.
    """
    gui = EZInput("Distinguishability_score", width="60%")
    gui.add_dropdown("features", core.FEATURES, "Features:", value=core.FEATURES[0],
                     remember_value=False)
    gui.add_bounded_int_text("permutations", "Permutations for the p-value:", vmin=0,
                             vmax=10000, value=200, remember_value=False)

    def run():
        table, scores = comparison.score(gui["features"].value, gui["permutations"].value,
                                         random_state=comparison.experiment.random_seed)
        display(table.set_index("method").round(3))
        _plot_scores(comparison, scores)
        far = table[(table.null_AUC - 0.5).abs() > 0.2]
        if len(far):
            print("⚠️ Null-control AUC far from 0.5 for " + ", ".join(far.method)
                  + ": simulate more realisations.")

    def save():
        if comparison.score_table is None:
            raise ValueError("Compute the score first.")
        path = os.path.abspath(gui["filename"].value)
        comparison.score_table.to_csv(path, index=False)
        print(f"✅ Saved {path}")

    _action(gui, "run", "Compute distinguishability", run)
    gui.add_text("filename", "Save table as:", value="distinguishability.csv", remember_value=False)
    _action(gui, "save", "Save table", save, icon="fa-save", colour=update_colour)
    gui.add_output("output")
    return gui


def sweep_widget(comparison):
    """
    Widget to compute distinguishability across the values of one parameter.

    For every value, both structures are simulated again with all other
    settings unchanged, and scored; the experiment is restored afterwards.
    """
    gui = EZInput("Distinguishability_sweep", width="60%")
    gui.add_dropdown("parameter", core.SWEEP_PARAMETERS, "Parameter:",
                     value=core.SWEEP_PARAMETERS[0], remember_value=False)
    gui.add_text("values", "Values (comma separated):", value="0.05, 0.2, 0.6, 1",
                 remember_value=False)
    gui.add_int_slider("n", "Realisations per structure and value:", min=4, max=200, value=20,
                       remember_value=False)
    gui.add_dropdown("features", core.FEATURES, "Features:", value=core.FEATURES[0],
                     remember_value=False)
    gui.add_bounded_int_text("permutations", "Permutations for the p-value:", vmin=0,
                             vmax=10000, value=200, remember_value=False)
    gui.add_HTML("integrity_header", "<i>For structural integrity: distances that group "
                 "epitopes into subunits and connect them (Å)</i>")
    gui.add_bounded_float_text("small_cluster", "Small cluster (Å):", vmin=1, vmax=10000,
                               value=100, remember_value=False)
    gui.add_bounded_float_text("large_cluster", "Large cluster (Å):", vmin=1, vmax=10000,
                               value=300, remember_value=False)

    def run():
        parameter = gui["parameter"].value
        values = _parse_values(gui["values"].value)
        if not values:
            raise ValueError("Give at least one value.")
        n_runs = len(values) * 2 * gui["n"].value
        print(f"Running {n_runs} realisations...")
        table = _quiet(comparison.sweep, parameter, values, gui["n"].value, gui["features"].value,
                       gui["permutations"].value, comparison.experiment.random_seed,
                       gui["small_cluster"].value, gui["large_cluster"].value)
        display(table.round(3))
        fig, ax = plt.subplots(figsize=(4.8, 3.3))
        for modality, d in table.groupby("method", sort=False):
            ax.errorbar(d[parameter], d["AUC"], yerr=[d["AUC"] - d["AUC_low"], d["AUC_high"] - d["AUC"]],
                        marker="o", capsize=3, label=modality)
        ax.axhline(0.5, ls=":", c="grey", label="chance")
        ax.set_ylim(0.3, 1.02)
        ax.set_xlabel(parameter)
        ax.set_ylabel("Distinguishability (AUC)")
        ax.set_title(" vs ".join(comparison.names))
        ax.legend(frameon=False, fontsize=8)
        plt.tight_layout()
        plt.show()

    def save():
        if comparison.sweep_table is None:
            raise ValueError("Run the sweep first.")
        path = os.path.abspath(gui["filename"].value)
        comparison.sweep_table.to_csv(path, index=False)
        print(f"✅ Saved {path}")

    _action(gui, "run", "Run sweep", run)
    gui.add_text("filename", "Save table as:", value="distinguishability_sweep.csv",
                 remember_value=False)
    _action(gui, "save", "Save table", save, icon="fa-save", colour=update_colour)
    gui.add_output("output")
    return gui


# ---------------------------------------------------------------- export
def export_positions_widget(experiment):
    """
    Widget to simulate the current sample and export its positions.

    Writes the emitter positions (every imaging method) and the simulated
    localisations (SMLM) as ThunderSTORM-style CSV tables, with a file of the
    parameters that produced them.
    """
    gui = EZInput("Export_positions", width="60%")
    gui.add_text("directory", "Output folder:", value="vlab4mic_positions", remember_value=False)
    gui.add_text("name", "File name prefix:", value="", remember_value=False)

    def run():
        directory = os.path.abspath(gui["directory"].value)
        _quiet(experiment.run_simulation)
        written = _quiet(experiment.export_positions, directory, name=gui["name"].value)
        print(f"✅ {len(written)} files written to {directory}:")
        for path in written:
            print("  ", os.path.basename(path))
        tables = [p for p in written if p.endswith(".csv")]
        if tables:
            example = next((p for p in tables if "locali" in os.path.basename(p).lower()), tables[0])
            print(f"\nFirst rows of {os.path.basename(example)}:")
            display(pd.read_csv(example).head())
        if IN_COLAB:
            from google.colab import files

            files.download(shutil.make_archive(directory, "zip", directory))

    _action(gui, "run", "Simulate and export", run, icon="fa-save")
    gui.add_output("output")
    return gui
