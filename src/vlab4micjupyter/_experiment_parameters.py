"""
_experiment_parameters
----------------------

This module provides EZInput-based widget interfaces for selecting and configuring experiment parameters
in the virtual microscopy simulation workflow. It enables interactive selection of structures, probes, sample parameters,
imaging modalities, and running experiments within Jupyter notebooks.

Functions
---------

- ui_select_structure(experiment):
    Returns a widget for selecting the experiment structure.

- update_widgets_visibility(ezwidget, visibility_dictionary):
    Utility to show/hide widgets in an EZInput widget based on a visibility dictionary.

- ui_select_probe(experiment, **kwargs):
    Returns a widget for selecting and adding probes to the experiment.

- ui_select_sample_parameters(experiment):
    Returns a widget for configuring sample parameters (e.g., number of particles, random orientations).

- ui_select_modality(experiment):
    Returns a widget for selecting and previewing imaging modalities.

- ui_run_experiment(experiment):
    Returns a widget for running the experiment and saving results.


Each function returns an EZInput-based widget for use in a Jupyter notebook.
"""

from ezinput import EZInput
import matplotlib.pyplot as plt
import copy
from IPython.display import display, clear_output
import ipywidgets as widgets
import io
from ipyfilechooser import FileChooser
import copy
from .matplotlib_plots import slider_normalised
import numpy as np
import tifffile as tif
from IPython.utils import io
from pathlib import Path
import yaml

select_colour = "#4daf4ac7"
remove_colour = "#ff8000da"
update_colour = "#00bfffda"

select_icon = "fa-check"
add_icon = "fa-plus"
remove_icon = "fa-minus"
clear_icon = "fa-trash"
loding_icon = "fa-spinner fa-spin"
update_icon = "fa-wrench"  # create
toggle_icon = "fa-eye-slash"
upload_icon = "fa-upload"

local_configuration_dir = Path.home() / "vlab4micjupyter"

def ui_select_structure(experiment):
    """
    Create a widget for selecting the experiment structure.

    Parameters
    ----------
    experiment : ExperimentParametrisation
        The experiment object containing available structures.

    Returns
    -------
    EZInput
        Widget for structure selection.
    """
    gui = EZInput("Select_structure")

    def select_structure(elements):
        elements["label_1"].value = "Loading..."
        elements["select_structure"].icon = loding_icon
        # elements["select_structure"].disabled = True
        for wgt in elements.keys():
            elements[wgt].disabled = True
        #experiment.structure_id = experiment.structures_info_list[
        #    elements["structures"].value
        #]
        experiment.select_structure(
            structure_id=experiment.structures_info_list[
                elements["structures"].value
            ],
            build=True
        )
        #with io.capture_output() as captured:
        #    experiment.build(modules="structure")
        update_structure_list()
        # elements["select_structure"].disabled = False
        elements["select_structure"].icon = select_icon
        for wgt in elements.keys():
            elements[wgt].disabled = False
        elements["label_1"].value = "Structure loaded successfully."

    def select_structure_from_file(b):
        gui["label_1"].value = "Loading..."
        gui["select_structure"].icon = loding_icon
        for wgt_name in gui.elements.keys():
            gui[wgt_name].disabled = True
        filepath = gui["File"].selected
        filename = gui["File"].selected_filename
        experiment.select_structure(
            structure_id=filename.split(".")[0], 
            structure_path=filepath
        )
        update_structure_list()
        gui["select_structure"].icon = select_icon
        for wgt_name in gui.elements.keys():
            gui[wgt_name].disabled = False
        gui["label_1"].value = "Structure loaded successfully."


    def update_structure_list():
        if experiment.structure_id is not None:
            gui["Current_structure"].value = (
                "Current structure selected: " + experiment.structure_id
            )
        else:
            gui["Current_structure"].value = (
                "Current structure selected: " + "No structure selected yet."
            )

    def toggle_advanced_parameters(b):
        widgets_visibility["advanced_param_header"] = not widgets_visibility[
            "advanced_param_header"
        ]
        widgets_visibility["File"] = not widgets_visibility["File"]
        widgets_visibility["select_structure_from_file"] = not widgets_visibility[
            "select_structure_from_file"
        ]
        update_widgets_visibility(gui, widgets_visibility)
    
    current_structure_text = None
    if experiment.structure_id is not None:
        current_structure_text = "Current structure selected: " + experiment.structure_id
    else:
        current_structure_text = "Current structure selected: No structure selected yet"

    gui.add_HTML("Current_structure",
                 current_structure_text,
                 style=dict(font_weight="bold", font_size="20px"))
    gui.add_dropdown(
        "structures",
        description="Select Structure:",
        options=experiment.structures_info_list.keys(),
    )
    gui.add_label(
        None,
        "Note: Time for structure loading varies depending on the size of the structure"
    )
    gui.elements["toggle_advanced_parameters"] = widgets.Button(
        description="Load structure from file"
    )
    # advanced parameters
    gui.add_HTML(
        "advanced_param_header",
        "<b>Upload a PDB/CIF file</b>",
        style=dict(font_size="15px"),
    )
    gui.add_file_upload(
        "File",
        description="Select from file",
        accept=["*.pdb", "*.cif"],
        save_settings=False,
    )
    gui.elements["select_structure_from_file"] = widgets.Button(
        description="Select structure from file",
        icon=select_icon,
        style={"button_color": select_colour}
    )
    gui.add_callback(
        "select_structure",
        select_structure,
        gui.elements,
        description="Select structure",
        icon=select_icon,
        style={"button_color": select_colour},
    )
    gui["toggle_advanced_parameters"].on_click(toggle_advanced_parameters)
    gui["select_structure_from_file"].on_click(select_structure_from_file)
    widgets_visibility = {}
    _unstyle_widgets(gui, widgets_visibility)
    toggle_advanced_parameters(True)
    return gui


def update_widgets_visibility(ezwidget, visibility_dictionary):
    """
    Show or hide widgets in an EZInput widget based on a visibility dictionary.

    Parameters
    ----------
    ezwidget : EZInput
        The EZInput widget containing elements to show/hide.
    visibility_dictionary : dict
        Dictionary mapping widget names to booleans (True to show, False to hide).

    Returns
    -------
    None
    """
    for widgetname in visibility_dictionary.keys():
        if visibility_dictionary[widgetname]:
            ezwidget[widgetname].layout.display = "inline-flex"
        else:
            ezwidget[widgetname].layout.display = "None"


def _unstyle_widgets(ezwidget, visibility_dictionary):
    for wgt in ezwidget.elements.keys():
        visibility_dictionary[wgt] = True
        if isinstance(ezwidget[wgt], widgets.Button):
            ezwidget.elements[wgt].layout = widgets.Layout(
                width="50%",
                display="inline-flex",
                align_items="center",
                justify_content="center",
            )
        else:
            ezwidget.elements[wgt].layout = widgets.Layout(
                width="50%", display="inline-flex"
            )


def ui_select_probe(experiment, local_configuration_dir = local_configuration_dir, **kwargs):
    """
    Create a widget for selecting and adding probes to the experiment.

    Parameters
    ----------
    experiment : ExperimentParametrisation
        The experiment object containing probe configuration.

    Returns
    -------
    EZInput
        Widget for probe selection and addition.
    """
    experiment.remove_probes()
    probes_gui = EZInput(title="Labels")
    visibility_widgets = dict()
    probe_options = []
    probe_template_names = []
    probe_template_names.append("Direct probe (epitopes as emitters)")
    if (
        experiment.structure_id
        in experiment.config_probe_per_structure_names.keys()
    ):
        probe_list = experiment.config_probe_per_structure_names[
            experiment.structure_id
        ]
        probe_options.extend(copy.copy(probe_list))
    # add probes with no targets
    for probe_name in experiment.config_global_probes_names:
        if experiment.config_probe_params[probe_name]["target"]["type"]:
            probe_options.append(probe_name)
    for probe_name in experiment.config_probe_models_names:
        probe_options.append(probe_name)
        probe_template_names.append(probe_name)

    # methods
    def select_probe(values):
        experiment.add_probe(
            probe_template=values["select_probe_template"].value,
        )

        experiment.set_structural_integrity(reset_parameters=True)

        probes_gui["create_particle"].disabled = False
        update_probe_list()

    def select_custom_probe(b):
        #probe_template = probes_gui["select_probe_template"].value
        if probes_gui["select_custom_probe_template"].value == "Direct probe (epitopes as emitters)":
            probe_distance_to_epitope = 0
            probe_template = "NHS_ester" # minimal template 
        else:
            probe_template = probes_gui["select_custom_probe_template"].value
            probe_distance_to_epitope = probes_gui["distance_from_epitope"].value
        probe_name = probes_gui["probe_name"].value
        labelling_efficiency = probes_gui["labelling_efficiency"].value
        
        probe_target_type = options_dictionary[probes_gui["mock_type"].value]
        probe_target_value = probes_gui["mock_type_options1"].value
        probe_target_value2 = probes_gui["mock_type_options2"].value
        probe_target_extra_option= probes_gui["text_options"].value 
        if probes_gui["use_DoL"].value:
            probe_DoL = probes_gui["probe_DoL"].value
        else:
            probe_DoL = None
        probe_fluorophore = probes_gui["fluorophore"].value
        save_new_fluorophore = probes_gui["create_fluorophore"].value
        if probe_fluorophore == "<Create new fluorophore>":
            fluorophore_parameters = copy.deepcopy(experiment.fluorophore_parameters_template)
            probe_fluorophore = probes_gui["fluorophore_name"].value
            fluorophore_parameters["emission"]["photon_yield"] = probes_gui["photon_yield"].value
            fluorophore_parameters["emission"]["photobleaching_rate"] = probes_gui["photobleaching_rate"].value
            if save_new_fluorophore:
                config_fluorophore_dir = local_configuration_dir / "fluorophores"
                if config_fluorophore_dir.exists():
                    local_file = config_fluorophore_dir / f"{probe_fluorophore}.yaml"
                with open(local_file, "w") as file:
                    yaml.safe_dump(fluorophore_parameters, file)
        else:
            fluorophore_parameters = None
        as_linker = probes_gui["as_linker"].value
        if probes_gui["tilt"].value:
            probe_tilt_theta = probes_gui["tilt_theta"].value
        else:
            probe_tilt_theta = None
        if probes_gui["wobble"].value:
            probe_wobble_theta = probes_gui["wobble_theta"].value
        else:
            probe_wobble_theta = None
        # Handle structural_integrity parameters
        structural_integrity_fraction = probes_gui["structural_integrity_fraction"].value
        structural_integrity_small_cluster = probes_gui["structural_integrity_small_cluster"].value
        structural_integrity_large_cluster = probes_gui["structural_integrity_large_cluster"].value

        # Set structural_integrity parameters in experiment if all are provided and non-zero
        if (
            structural_integrity_fraction >= 0
            and structural_integrity_small_cluster > 0
            and structural_integrity_large_cluster > 0
        ):
            experiment.set_structural_integrity(
                        structural_integrity=structural_integrity_fraction,
                        structural_integrity_small_cluster=structural_integrity_small_cluster,
                        structural_integrity_large_cluster=structural_integrity_large_cluster
                    )
        else:
            experiment.set_structural_integrity(reset_parameters=True)

        if as_linker:
            options_per_type1["Primary_Probe"] = [
                probe_name,
            ]
        if probe_target_type == "Sequence":
            if probe_target_value == "N/A":
                peptide_motif=None
                probe_target_value = probe_target_extra_option
            else:
                peptide_motif={
                    "chain_name": probe_target_value,
                    "position": probe_target_value2,
                }
                probe_target_value = None
            experiment.add_probe(
                probe_template=probe_template,
                probe_name=probe_name,
                probe_target_type=probe_target_type,
                probe_target_value= probe_target_value,
                peptide_motif = peptide_motif,
                labelling_efficiency=labelling_efficiency,
                probe_distance_to_epitope=probe_distance_to_epitope,
                as_primary=as_linker,
                probe_tilt_theta=probe_tilt_theta,
                probe_wobble_theta=probe_wobble_theta,
                probe_DoL=probe_DoL,
                probe_fluorophore=probe_fluorophore,
                fluorophore_parameters=fluorophore_parameters,
            )
        elif probe_target_type == "Atom_residue":
            residue = [probe_target_value,]
            if probe_target_value2 == "All":
                chains = None
            else:
                chains = list(probe_target_value2)
            if probe_target_extra_option == '':
                position = None
            else:
                position = int(probe_target_extra_option)
            atom = ["CA",]
            probe_target_value_dictionary = dict(
                atoms=atom, 
                residues=residue,
                position=position,
                chains=chains)
            experiment.add_probe(
                probe_template=probe_template,
                probe_name=probe_name,
                probe_target_type=probe_target_type,
                probe_target_value=probe_target_value_dictionary,
                labelling_efficiency=labelling_efficiency,
                probe_distance_to_epitope=probe_distance_to_epitope,
                as_primary=as_linker,
                probe_tilt_theta=probe_tilt_theta,
                probe_wobble_theta=probe_wobble_theta,
                probe_DoL=probe_DoL,
                probe_fluorophore=probe_fluorophore,
                fluorophore_parameters=fluorophore_parameters,
            )
        elif probe_target_type == "Primary":
            experiment.add_probe(
                probe_template=probe_template,
                probe_name=probe_name,
                probe_target_type=probe_target_type,
                probe_target_value=probe_target_value,
                labelling_efficiency=labelling_efficiency,
                probe_distance_to_epitope=probe_distance_to_epitope,
                as_primary=as_linker,
                probe_tilt_theta=probe_tilt_theta,
                probe_wobble_theta=probe_wobble_theta,
                probe_DoL=probe_DoL,
                probe_fluorophore=probe_fluorophore,
                fluorophore_parameters=fluorophore_parameters,
            )
        probes_gui["create_particle"].disabled = False
        update_probe_list()

    def update_probe_list():
        probes_gui["message1"].value = ""
        for probe, probe_params in experiment.probe_parameters.items():
            probes_gui["message1"].value += probe + " (fluorophore: " + probe_params["fluorophore_id"] + ")" + "<br>"

    def create_particle(b):
        probes_gui["message2"].value = "Creating labelled structure..."
        with io.capture_output() as captured:
            experiment.build(modules=["particle"])
        probes_gui["add_probe"].disabled = True
        probes_gui["create_particle"].disabled = True
        if experiment.generators_status("particle"):
            probes_gui["message2"].value = (
                "Labelled structure created successfully!"
            )
        else:
            probes_gui["message2"].value = (
                "Labelled structure creation failed. Check the logs for details."
            )

    def show_probe_info(change):
        probe_template = probes_gui["select_probe_template"].value
        #probes_gui["probe_name"].value = probe_template
        if probe_template in experiment.config_probe_params.keys():
            info_text = "<b>Target info: </b>"
            probe_info = experiment.config_probe_params[probe_template]
            if probe_info["target"]["type"] == "Atom_residue":
                target_type = "residue"
                target_value = probe_info["target"]["value"]["residues"]
                info_text += f"This probe targets the {target_type}: "
                info_text += f"{target_value}<br>"
            elif probe_info["target"]["type"] == "Sequence":
                target_type = "protein sequence"
                target_value = probe_info["target"]["value"]
                info_text += f"This probe targets the {target_type}: "
                info_text += f"{target_value}<br>"
            else:
                target_type = probe_info["target"]["type"]
                target_value = probe_info["target"]["value"]
                info_text += f"This probe model does not specify a target epitope.<br> If selected, it will be assigned a random target from the selected structure.<br>"
            info_text += f"<b>PDB Model for probe: </b>{probe_info['model']['ID']}<br>"
            probes_gui["probe_info"].value = info_text
        else:
            probes_gui["probe_info"].value = (
                "No information available for this probe."
            )

    def type_dropdown_change(change):
        probes_gui["mock_type_options1"].options = options_per_type1[
            change.new
        ]
        if options_per_type1[change.new] is not None:
            probes_gui["mock_type_options1"].value = options_per_type1[change.new][
                0
            ]
        else:
            probes_gui["mock_type_options1"].value = None
        probes_gui["mock_type_options2"].options = options_per_type2[
            change.new
        ]
        if options_per_type2[change.new] is not None:
            probes_gui["mock_type_options2"].value = options_per_type2[change.new][
                0
            ]
        else:
            probes_gui["mock_type_options2"].value = None

    def clear_probes(b):
        experiment.remove_probes()
        # Clear structural_integrity parameters when clearing probes
        experiment.structural_integrity_eps["structural_integrity"] = 0.0
        experiment.structural_integrity_eps["eps1"] = 20.0
        experiment.structural_integrity_eps["eps2"] = 100.0
        experiment.structural_integrity_eps["use_structural_integrity"] = False
        probes_gui["message1"].value = "No probes selected yet."
        probes_gui["message2"].value = "No labelled structure created yet."
        probes_gui["add_probe"].disabled = False
        probes_gui["create_particle"].disabled = True
        update_probe_list()

    # widgets
    probes_gui.add_HTML(tag="Header_message", value="<b>Selected probes:</b>")
    probes_gui.add_HTML(
        "message1",
        "No probes selected yet.",
        style=dict(font_weight="bold", font_size="15px"),
    )
    probes_gui.add_HTML(
        "divisor1",
        "<b></b> <hr> ",
        style=dict(font_size="15px"),
    )
    probes_gui.add_HTML(
        "divisor2",
        "<b>Option 1: select an example probe </b>",
        style=dict(font_size="15px"),
    )
    probes_gui.add_dropdown(
        "select_probe_template",
        description="Example probes:",
        options=probe_options,
    )
    probes_gui.add_HTML("probe_info", "")
    probes_gui["select_probe_template"].observe(show_probe_info, names="value")
    probes_gui.add_callback(
        "add_probe",
        select_probe,
        probes_gui.elements,
        description="Select example probe",
        icon=add_icon,
    )
    probes_gui.add_HTML(
        "divisor3",
        "<b> </b> <hr> ",
        style=dict(font_size="15px"),
    )
    probes_gui.add_HTML(
        "divisor4",
        "<b>Option 2: Create a probe </b>",
        style=dict(font_size="15px"),
    )
    probes_gui.add_HTML(
        "divisortext",
        "Click on 'Create probe' to enable selection widgets. \n Notice that selecting a custom model overrides selections from option 1",
        style=dict(font_size="15px"),
    )
    probes_gui.elements["toggle_advanced_parameters"] = widgets.Button(
        description="Create probe",
        icon=toggle_icon
    )
    # advanced parameters
    probes_gui.add_HTML(
        "advanced_param_header",
        "<b>Select a probe model</b> <hr> ",
        style=dict(font_size="14px"),
    )
    def show_custom_probe_info(change):
        probe_template = probes_gui["select_custom_probe_template"].value
        info_text = "   "
        #probes_gui["probe_name"].value = probe_template
        if probe_template in experiment.config_probe_params.keys():
            probe_info = experiment.config_probe_params[probe_template]
            if probe_info['model']['ID'] is not None:
                info_text += f"<b>PDB Model for probe: </b>{probe_info['model']['ID']}<br>"
            else:
                info_text += "This probe model does not use a PDB structure"
            probes_gui["custom_probe_info"].value = info_text
        else:
            probes_gui["custom_probe_info"].value = (
                "This probe model does not use a PDB structure."
            )

    probes_gui.add_dropdown(
        tag="select_custom_probe_template",
        description="Choose a probe model:",
        options=probe_template_names,
    )
    probes_gui.add_HTML("custom_probe_info", "")
    probes_gui["select_custom_probe_template"].observe(show_custom_probe_info, names="value")
    probes_gui.add_text(
        tag="probe_name",
        value="Custom_Probe",
        description="Probe name",
    )
    probes_gui.add_float_slider(
        "labelling_efficiency",
        description="Labelling efficiency",
        min=0.0,
        max=1.0,
        value=1,
        step=0.1,
        continuous_update=False,
        style={"description_width": "initial"},
    )
    probes_gui.add_float_slider(
        "distance_from_epitope",
        description="Distance from epitope (Angstroms)",
        min=0.0,
        max=1000,
        value=1,
        step=0.1,
        continuous_update=False,
        style={"description_width": "initial"},
    )
    # change target type and value
    probes_gui.add_HTML(
        "target_selection_header",
        "<hr> <b>Epitope Definition</b>",
        style=dict(font_size="14px", color="darkblue"),
    )
    options_dictionary = dict(
        Protein="Sequence",
        Residue="Atom_residue",
        Primary_Probe="Primary",
        Sequence="Sequence",
        SiteSpecific="Atom_residue"
    )
    probes_gui.add_dropdown(
        "mock_type",
        options=list(options_dictionary.keys()),
        description="I want this probe to target a: ",
    )
    list_of_proteins = experiment.structure.list_protein_names()
    list_of_residues = [
        "ALA",
        "ARG",
        "ASN",
        "ASP",
        "CYS",
        "GLN",
        "GLU",
        "GLY",
        "HIS",
        "ILE",
        "LEU",
        "LYS",
        "MET",
        "PHE",
        "PRO",
        "SER",
        "THR",
        "TRP",
        "TYR",
        "VAL",
    ]
    options_per_type1 = dict(
        Protein=list_of_proteins,
        Residue=list_of_residues,
        Primary_Probe=[
            None,
        ],
        Sequence=["N/A",],
        SiteSpecific=list_of_residues,
    )
    chain_options = ["All",]
    for i in copy.copy(list(experiment.structure.chains_dict.keys())):
        chain_options.append(i)
    # experiment.structure.CIFdictionary["_chem_comp.id"]
    options_per_type2 = dict(
        Protein=["cterminal", "nterminal"],
        Residue=chain_options,
        Primary_Probe=[
            None,
        ],
        Sequence=["N/A",],
        SiteSpecific=chain_options
    )
    probes_gui.add_dropdown(
        "mock_type_options1",
        options=options_per_type1[probes_gui["mock_type"].value],
        description="Which one: ",
    )
    probes_gui.add_dropdown(
        "mock_type_options2",
        options=options_per_type2[probes_gui["mock_type"].value],
        description="Region in peptide / Peptide chain: ",
    )
    probes_gui.add_HTML(
        "epitope_options",
        "<i>    Use the text field to specify parameters for Sequence or SiteSpecific. <br>" \
        "Sequence: type the sequence in single-letter code. SiteSpecific: type the residue position.</i>",
    )
    probes_gui.add_text(
        "text_options",
        value=None,
        description="Sequence / Position"
    )
    probes_gui.add_HTML(
        "as_linker_info",
        "Activate this option if you intent to use a secondary that recognises the current probe",
    )
    probes_gui.add_checkbox(
        "as_linker",
        description="Model as primary with epitope for secondary probe",
        value=False,
    )
    probes_gui.add_checkbox("tilt", description="Enable tilt", value=False)
    probes_gui.add_float_slider(
        "tilt_theta",
        value=0,
        min=0,
        max=90,
        step=1,
        description="Tilt range (degrees)",
    )
    probes_gui.add_checkbox("wobble", description="Enable wobble", value=False)
    probes_gui.add_float_slider(
        "wobble_theta",
        value=10,
        min=0,
        max=45,
        step=1,
        description="Wobble cone range (degrees)",
    )
    probes_gui.add_HTML(
        "probe_conjugation_section_header",
        "<hr> <b>Probe conjugation parameters</b>",
        style=dict(font_size="14px", color="darkblue"),
    )
    probes_gui.add_checkbox(
        tag="use_DoL",
        description="Use Degree of Labelling (DOL) for probe conjugation",
        value=False
    )
    probes_gui.add_bounded_int_text(
        tag="probe_DoL",
        description="Degree of labelling (DOL)",
        vmin=0,
        vmax=1000,
        value=0
    )
    ## Fluorophore section
    # check for local configuration files for fluorophores
    probes_gui.add_HTML(
        "fluorophore_section_header",
        "<hr> <b>Fluorophore Parameters</b>",
        style=dict(font_size="14px", color="darkblue"),
    )
    fluorophore_options = ["<Create new fluorophore>", ]
    experiment_directory = Path(experiment.config_directories["fluorophores"])
    for file in experiment_directory.iterdir():
        if file.suffix == ".yaml":
            fluorophore_name = file.stem
            if fluorophore_name != "_template_":
                fluorophore_options.append(fluorophore_name) 
    config_fluorophore_dir = local_configuration_dir / "fluorophores"
    if config_fluorophore_dir.exists():
        for file in config_fluorophore_dir.iterdir():
            if file.suffix == ".yaml":
                fluorophore_name = file.stem
                if fluorophore_name not in fluorophore_options:
                    with open(file, "r") as f:
                        local_fluo_pars = yaml.safe_load(f)
                    fluorophore_options.append(fluorophore_name)
                    experiment.fluorophore_parameters[fluorophore_name] = local_fluo_pars
    probes_gui.add_dropdown(
        "fluorophore",
        options=fluorophore_options,
        description="Conjugated fluorophore: ",
    )
    probes_gui.add_int_slider(
        tag="photon_yield",
        description="Photon yield (photons per second)",
        min=1000,
        max=100000,
        value=10000,
        step=1,
        continuous_update=False,
    )
    probes_gui.add_float_text(
        tag="photobleaching_rate",
        description="Photobleaching rate (/second)",
        value=0,
        continuous_update=False,
        style={"description_width": "initial"},
    )
    probes_gui.add_text(
        tag="fluorophore_name",
        description="Fluorophore name:",
        value="My_Fluorophore",
    )
    probes_gui.add_HTML(
        "fluorophore_creation_info",
        "<b>Note: Different fluorophores will be imaged in different channels by default.</b>",
        style=dict(font_size="12px", color="gray"),
    )
    probes_gui.add_checkbox(
        "create_fluorophore",
        description="Save new fluorophore in local configuration",
        value=False,
    )
    # structural_integrity parameters section
    probes_gui.add_HTML(
        "structural_integrity_section_header",
        "<hr> <b>Structural Integrity Parameters</b>",
        style=dict(font_size="14px", color="darkblue"),
    )
    probes_gui.add_HTML(
        "structural_integrity_info",
        "Model Structural Integrity in the macromolecular complex. All three parameters must be set to enable this feature.",
        style=dict(font_size="12px", color="gray"),
    )
    probes_gui.add_float_slider(
        "structural_integrity_fraction",
        description="Structural Integrity fraction (0-1)",
        min=0.0,
        max=1.0,
        value=1.0,
        step=0.1,
        continuous_update=False,
        style={"description_width": "initial"},
    )
    probes_gui.add_float_text(
        "structural_integrity_small_cluster",
        description="Small cluster distance (Å)",
        value=100.0,
        continuous_update=False,
        style={"description_width": "initial"},
    )
    probes_gui.add_float_text(
        "structural_integrity_large_cluster",
        description="Large cluster distance (Å)",
        value=200.0,
        continuous_update=False,
        style={"description_width": "initial"},
    )

    probes_gui.elements["add_custom_probe"] = widgets.Button(
        description="Select custom probe",
        disabled=False,
        icon=add_icon
    )
    probes_gui["mock_type"].observe(type_dropdown_change, names="value")

    #
    def toggle_advanced_parameters(b):
        probe_widgets_visibility["advanced_param_header"] = (
            not probe_widgets_visibility["advanced_param_header"]
        )
        # Probe template selection visibility
        probe_widgets_visibility["select_custom_probe_template"] = (
            not probe_widgets_visibility["select_custom_probe_template"]
        )
        probe_widgets_visibility["custom_probe_info"] = (
            not probe_widgets_visibility["custom_probe_info"]
        )
        probe_widgets_visibility["probe_name"] = not probe_widgets_visibility[
            "probe_name"
        ]
        probe_widgets_visibility["labelling_efficiency"] = (
            not probe_widgets_visibility["labelling_efficiency"]
        )
        probe_widgets_visibility["distance_from_epitope"] = (
            not probe_widgets_visibility["distance_from_epitope"]
        )
        # Target selection visibility
        probe_widgets_visibility["target_selection_header"] = (
            not probe_widgets_visibility["target_selection_header"]
        )
        probe_widgets_visibility["mock_type"] = not probe_widgets_visibility[
            "mock_type"
        ]
        probe_widgets_visibility["mock_type_options1"] = (
            not probe_widgets_visibility["mock_type_options1"]
        )
        probe_widgets_visibility["mock_type_options2"] = (
            not probe_widgets_visibility["mock_type_options2"]
        )
        probe_widgets_visibility["epitope_options"] = (
            not probe_widgets_visibility["epitope_options"]
        )
        probe_widgets_visibility["text_options"] = (
            not probe_widgets_visibility["text_options"]
        )
        probe_widgets_visibility["as_linker_info"] = (
            not probe_widgets_visibility["as_linker_info"]
        )
        probe_widgets_visibility["as_linker"] = not probe_widgets_visibility[
            "as_linker"
        ]
        probe_widgets_visibility["tilt"] = not probe_widgets_visibility[
            "tilt"
        ]
        probe_widgets_visibility["tilt_theta"] = (
            not probe_widgets_visibility["tilt_theta"]
        )
        probe_widgets_visibility["wobble"] = not probe_widgets_visibility[
            "wobble"
        ]
        probe_widgets_visibility["wobble_theta"] = (
            not probe_widgets_visibility["wobble_theta"]
        )
        # Probe conjugation visibility
        probe_widgets_visibility["probe_conjugation_section_header"] = (
            not probe_widgets_visibility["probe_conjugation_section_header"]
        )
        probe_widgets_visibility["use_DoL"] = (
            not probe_widgets_visibility["use_DoL"]
        )
        probe_widgets_visibility["probe_DoL"] = (
            not probe_widgets_visibility["probe_DoL"]
        )
        # Fluorophore parameters visibility
        probe_widgets_visibility["fluorophore_section_header"] = (
            not probe_widgets_visibility["fluorophore_section_header"]
        )
        probe_widgets_visibility["fluorophore"] = (
            not probe_widgets_visibility["fluorophore"]
        )
        probe_widgets_visibility["photon_yield"] = (
            not probe_widgets_visibility["photon_yield"]
        )
        probe_widgets_visibility["photobleaching_rate"] = (
            not probe_widgets_visibility["photobleaching_rate"]
        )
        probe_widgets_visibility["fluorophore_name"] = (
            not probe_widgets_visibility["fluorophore_name"]
        )
        probe_widgets_visibility["fluorophore_creation_info"] = (
            not probe_widgets_visibility["fluorophore_creation_info"]
        )
        probe_widgets_visibility["create_fluorophore"] = (
            not probe_widgets_visibility["create_fluorophore"]
        )
        # structural_integrity parameters visibility
        probe_widgets_visibility["structural_integrity_section_header"] = (
            not probe_widgets_visibility["structural_integrity_section_header"]
        )
        probe_widgets_visibility["structural_integrity_info"] = (
            not probe_widgets_visibility["structural_integrity_info"]
        )
        probe_widgets_visibility["structural_integrity_fraction"] = (
            not probe_widgets_visibility["structural_integrity_fraction"]
        )
        probe_widgets_visibility["structural_integrity_small_cluster"] = (
            not probe_widgets_visibility["structural_integrity_small_cluster"]
        )
        probe_widgets_visibility["structural_integrity_large_cluster"] = (
            not probe_widgets_visibility["structural_integrity_large_cluster"]
        )
        probe_widgets_visibility["add_custom_probe"] = (
            not probe_widgets_visibility["add_custom_probe"]
        )
        update_widgets_visibility(probes_gui, probe_widgets_visibility)
    probes_gui.add_HTML(
        "divisor5",
        "<b></b> <hr> ",
        style=dict(font_size="15px"),
    )
    probes_gui.elements["clear_probes"] = widgets.Button(
        description="Clear all probes",
        icon=clear_icon,
        style={"button_color": remove_colour}
    )
    probes_gui.elements["create_particle"] = widgets.Button(
        description="Select probes and create labelled structure",
        style={"button_color": select_colour},
        icon=select_icon,
        disabled=True
    )
    probes_gui.add_HTML(
        "message2",
        "No labelled structure created yet.",
        style=dict(font_weight="bold", font_size="15px"),
    )
    probe_widgets_visibility = {}
    _unstyle_widgets(probes_gui, probe_widgets_visibility)
    show_probe_info(True)
    show_custom_probe_info(True)
    probes_gui["create_particle"].on_click(create_particle)
    probes_gui["clear_probes"].on_click(clear_probes)
    probes_gui["toggle_advanced_parameters"].on_click(
        toggle_advanced_parameters
    )
    probes_gui["add_custom_probe"].on_click(select_custom_probe)
    toggle_advanced_parameters(True)  # Initialize with default visibility
    return probes_gui


def ui_select_sample_parameters(experiment):
    """
    Create a widget for configuring sample parameters such as number of particles and random orientations.

    Parameters
    ----------
    experiment : ExperimentParametrisation
        The experiment object containing sample parameters.

    Returns
    -------
    EZInput
        Widget for sample parameter configuration.
    """
    sample_gui = EZInput(title="Sample parameters")
    # Add widgets for sample parameters
    sample_gui.add_label(None, "Current sample parameters selected:")

    sample_gui.add_HTML("message", "")

    def update_message():
        if experiment.virtualsample_params.items() is None:
            sample_gui["message"].value = "No sample parameters selected yet."
        else:
            text = ""
            for param in [
                "number_of_particles",
                "random_orientations",
                "minimal_distance",
                "random_rotations",
            ]:
                value = experiment.virtualsample_params[param]
                text += f"{param}: {value}<br>"
            sample_gui["message"].value = text

    sample_gui.add_int_slider(
        "number_of_particles",
        description="Number of particles",
        min=1,
        max=20,
        value=1,
        continuous_update=False,
        style={"description_width": "initial"},
    )
    ####  advanced parameters ####
    sample_gui.add_HTML(
        tag="advanced_parameters_header",
        value="<b>Option 1: Parameterise virtual sample dimensions and labelled structure placement </b>",
        style=dict(font_size="20px")
    )
    ####  sample dimensions parameters ####
    sample_gui.add_HTML(
        tag="dimensions_header",
        value="<hr> <b>Virtual Sample dimensions</b>",
    )
    sample_gui.add_int_text(
        tag="sample_dimensionsXY",
        description = "Sample dimensions (XY, in nm)",
        value="1000",
    )
    sample_gui.add_int_text(
        tag="sample_dimensionsZ",
        description = "Sample dimensions (Z, in nm)",
        value="100",
    )
    ####  Labelled particle placing ####
    sample_gui.add_HTML(
        tag="positioning_header",
        value="<hr> <b>Labelled structure positioning</b>",
    )
    sample_gui.add_checkbox(
        "use_min_from_particle",
        value=True,
        description="Use minimal distance from labelled structure dimensions",
    )
    sample_gui.add_bounded_int_text(
        "minimal_distance_nm",
        description="Set minimal distance between particles (nm)",
        value=100,
        vmin=1,
        vmax=1000,
        step=1,
        style={"description_width": "initial"},
    )
    sample_gui.add_checkbox(
        "random",
        value=True,
        description="Randomise positions (enforced when there is more than one particle)",
        style={"description_width": "initial"},
    )
    sample_gui.add_text(
        tag="axial_offset",
        description = "Z offset (nm): ",
        value="",
    )
    ####  Labelled particle rotations and orientations ####
    sample_gui.add_HTML(
        tag="orientations_header",
        value="<hr> <b>Orientations of the labelled structures.</b>",
    )
    sample_gui.add_HTML(
        tag="orientations_options",
        value="<i> Set a global orientation for all structures or specify rotation angles from which to sample orientations. </i> " \
        "If a global orientation is set no random orientation will be generated.",
    )
    sample_gui.add_text(
        tag="sample_inital_orientation",
        description = "Global orientation of labelled structures (X,Y,Z)",
        value="",
    )
    sample_gui.add_HTML(
        tag="rotations_header",
        value="<b>Note:</b> For the following angles parameters, specify the list of values to use by writing them as a comma-separated list (e.g. 20,24,45)",
    )
    sample_gui.add_checkbox(
        "random_orientations", description="Randomise orientations", value=True
    )
    sample_gui.add_text(
        tag="xy_orientations",
        description = "XY angles (deg): ",
        value="",
    )
    sample_gui.add_text(
        tag="xz_orientations",
        description = "XZ angles (deg): ",
        value="",
    )
    sample_gui.add_text(
        tag="yz_orientations",
        description = "YZ angles (deg): ",
        value="",
    )
    sample_gui.add_checkbox(
        "random_rotations", description="Randomise rotations in plane", value=True
    )
    sample_gui.add_text(
        tag="rotation_angles",
        description = "Rotation angles (deg): ",
        value="",
    )
    sample_gui.add_HTML(
        tag="expansion_header",
        value="<hr> <b>Expansion factor.</b>",
    )
    sample_gui.add_float_text(
        tag="expansion_factor",
        description = "Expansion Factor",
        value = 1,
    )
    sample_gui.elements["advanced_parameters"] = widgets.Button(
        description="Toggle advanced parameters",
        icon=toggle_icon
    )
    sample_gui.elements["update_sample_parameters"] = widgets.Button(
        description="Update sample parameters",
        icon=update_icon,
        style={"button_color": update_colour}
    )
    sample_gui.elements["select_sample_parameters"] = widgets.Button(
        description="Select parameters and build virtual sample",
        disabled=False,
        icon=select_icon,
        style={"button_color": select_colour}
    )
    sample_gui.add_HTML(
        tag="fileupload_header",
        value="<b>Option 2: Parameterise virtual sample from an image. </b>",
        style=dict(font_size="20px")
    )
    sample_gui.add_HTML(
        tag="fileupload_header_note",
        value="<b>Note:</b> The image will be used to detect particle positions based on intensity peaks.",
    )
    sample_gui.add_file_upload(
        "Image1",
        description="Select from file",
        accept=["*.tif","*.tiff"],
        save_settings=False,
    )
    sample_gui.add_bounded_float_text(
        "pixel_size",
        description="Pixel size of image (nm)",
        value=100,
        vmin=0.01,
        vmax=1000,
        step=1,
        style={"description_width": "initial"},
    )
    sample_gui.add_bounded_int_text(
        "background_intensity",
        description="Background intensity of image",
        value=0,
        vmin=0,
        vmax=100000,
        step=1,
        style={"description_width": "initial"},
    )
    sample_gui.add_bounded_int_text(
        "blur_sigma",
        description="Gaussian blur to apply (pixels)",
        value=0,
        vmin=0,
        vmax=1000,
        step=1,
        style={"description_width": "initial"},
    )
    sample_gui.add_bounded_int_text(
        "intensity_threshold",
        description="Intensity threshold for particle detection",
        value=0,
        vmin=0,
        vmax=10000,
        step=1,
        style={"description_width": "initial"},
    )
    sample_gui.add_bounded_float_text(
        "min_distance_nm",
        description="Minimal distance (nm)",
        value=100,
        vmin=0.01,
        vmax=20000,
        step=1,
        style={"description_width": "initial"},
    )
    sample_gui.add_dropdown(
        "detection_method",
        description="Detection method",
        options=["Local Maxima", "Mask"],
        value="Local Maxima",
        style={"description_width": "initial"},
    )
    sample_gui.add_bounded_int_text(
        "npositions",
        description="Number of particles to place",
        value=1,
        vmin=0,
        vmax=10000,
        step=1,
        style={"description_width": "initial"},
    )
    
    # elevation image
    sample_gui.add_file_upload(
        "Image2",
        description="Select from file",
        accept=["*.tif","*.tiff"],
        save_settings=False,
    )
    sample_gui.add_bounded_int_text(
        "max_elevation",
        description="Maximum elevation (nm)",
        value=100,
        vmin=0,
        vmax=1000,
        step=1,
        style={"description_width": "initial"},
    )
    sample_gui.elements["upload_and_set"] = widgets.Button(
        description="Load image and select parameters",
        disabled=False,
        icon=upload_icon,
        style={"button_color": select_colour}
    )
    sample_gui.add_HTML(
        "advanced_params_feedback", "", style=dict(font_weight="bold")
    )

    
    def update_parameters(b):
        random_rotations = sample_gui["random_rotations"].value
        random_orientations = sample_gui["random_orientations"].value
        sample_dimensions= [
            sample_gui["sample_dimensionsXY"].value,
            sample_gui["sample_dimensionsXY"].value,
            sample_gui["sample_dimensionsZ"].value]
        rotation_angles = None
        xy_orientations = None
        xz_orientations = None
        yz_orientations = None
        axial_offset = None
        minimal_distance = None
        sample_inital_orientation_list = list(sample_gui["sample_inital_orientation"].value.split(","))
        if len(sample_inital_orientation_list) == 3:
            sample_inital_orientation = [float(x) for x in sample_inital_orientation_list ]
        else:
            sample_inital_orientation = None
        if random_rotations and sample_gui["rotation_angles"].value != "":
            # parse string
            rotation_angles_value = sample_gui["rotation_angles"].value
            rotation_angles_strings = rotation_angles_value.split(",")
            rotation_angles = [int(i) for i in rotation_angles_strings]
        if random_orientations and sample_gui["xy_orientations"].value != "":
            # parse string
            value_1 = sample_gui["xy_orientations"].value
            strings_1 = value_1.split(",")
            xy_orientations = [int(i) for i in strings_1]
        if random_orientations and sample_gui["xz_orientations"].value != "":
            # parse string
            value_2 = sample_gui["xz_orientations"].value
            strings_2 = value_2.split(",")
            xz_orientations = [int(i) for i in strings_2]
        if random_orientations and sample_gui["yz_orientations"].value != "":
            # parse string
            value_3 = sample_gui["yz_orientations"].value
            strings_3 = value_3.split(",")
            yz_orientations = [int(i) for i in strings_3]
        if random_orientations and sample_gui["axial_offset"].value != "":
            # parse string
            value_4 = sample_gui["axial_offset"].value
            strings_4 = value_4.split(",")
            axial_offset = [int(i) for i in strings_4]
        
        if sample_gui["use_min_from_particle"].value:
            minimal_distance = None
        else:
            minimal_distance = sample_gui["minimal_distance_nm"].value
        experiment.set_virtualsample_params(
            number_of_particles=sample_gui["number_of_particles"].value,
            random_orientations=random_orientations,
            minimal_distance=minimal_distance,
            random_rotations=random_rotations,
            rotation_angles=rotation_angles,
            xy_orientations=xy_orientations,
            xz_orientations=xz_orientations,
            yz_orientations=yz_orientations,
            axial_offset=axial_offset,
            sample_dimensions=sample_dimensions,
            sample_inital_orientation=sample_inital_orientation,
        )
        update_message()

    def select_virtual_sample_parameters(b):
        expansion_factor = sample_gui["expansion_factor"].value
        with io.capture_output() as captured:
            experiment.build(modules=["coordinate_field"])
            if expansion_factor > 1:
                experiment.coordinate_field.expand_isotropically(factor=expansion_factor)
            experiment.build(modules=["imager"])
            update_message()

    def upload_and_set(b):
        if sample_gui["Image1"].selected:
            filepath = sample_gui["Image1"].selected
            img = tif.imread(filepath)
            pixelsize = sample_gui["pixel_size"].value
            try:
                filepath2 = sample_gui["Image2"].selected
                img2 = tif.imread(filepath2)
                max_elevation_nm = sample_gui["max_elevation"].value
            except:
                img2 = None
                max_elevation_nm = None
            min_distance = None
            if sample_gui["detection_method"].value == "Local Maxima":
                mode = "localmaxima"
            elif sample_gui["detection_method"].value == "Mask":
                mode = "mask"
            else:
                raise ValueError("Unknown detection method selected.")
            if sample_gui["min_distance_nm"].value:
                min_distance = sample_gui["min_distance_nm"].value
            sigma = sample_gui["blur_sigma"].value
            background = sample_gui["background_intensity"].value
            threshold = sample_gui["intensity_threshold"].value
            positions_are_epitopes = True
            normalise_elevation = True
            npositions = sample_gui["npositions"].value
            experiment.set_virtualsample_params(
                random_orientations=False,
                random_rotations=False,
            )
            experiment.use_image_for_positioning(
                img=img,
                mode=mode,
                sigma=sigma,
                background=background,
                threshold=threshold,
                pixelsize=pixelsize,
                min_distance=min_distance,
                npositions=npositions,
                elevation_img=img2,
                normalise_elevation=normalise_elevation,
                max_elevation_nm=max_elevation_nm,
                positions_are_epitopes=positions_are_epitopes,
            )
            update_message()

    def toggle_advanced_parameters(b):
        widgets_visibility["advanced_parameters_header"] = (
            not widgets_visibility["advanced_parameters_header"]
        )
        widgets_visibility["dimensions_header"] = not widgets_visibility[
            "dimensions_header"
        ]
        widgets_visibility["sample_dimensionsXY"] = not widgets_visibility[
            "sample_dimensionsXY"
        ]
        widgets_visibility["sample_dimensionsZ"] = not widgets_visibility[
            "sample_dimensionsZ"
        ]
        widgets_visibility["positioning_header"] = not widgets_visibility[
            "positioning_header"
        ]
        widgets_visibility["minimal_distance_nm"] = not widgets_visibility[
            "minimal_distance_nm"
        ]
        widgets_visibility["use_min_from_particle"] = not widgets_visibility[
            "use_min_from_particle"
        ]
        widgets_visibility["orientations_header"] = not widgets_visibility[
            "orientations_header"
        ]
        widgets_visibility["orientations_options"] = not widgets_visibility[
            "orientations_options"
        ]
        
        widgets_visibility["sample_inital_orientation"] = not widgets_visibility[
            "sample_inital_orientation"
        ]
        widgets_visibility["rotations_header"] = not widgets_visibility[
            "rotations_header"
        ]
        widgets_visibility["rotation_angles"] = not widgets_visibility[
            "rotation_angles"
        ]
        widgets_visibility["xy_orientations"] = not widgets_visibility[
            "xy_orientations"
        ]
        widgets_visibility["xz_orientations"] = not widgets_visibility[
            "xz_orientations"
        ]
        widgets_visibility["yz_orientations"] = not widgets_visibility[
            "yz_orientations"
        ]
        widgets_visibility["axial_offset"] = not widgets_visibility[
            "axial_offset"
        ]
        widgets_visibility["expansion_header"] = not widgets_visibility[
            "expansion_header"
        ]
        widgets_visibility["expansion_factor"] = not widgets_visibility[
            "expansion_factor"
        ]
        widgets_visibility["fileupload_header"] = (
            not widgets_visibility["fileupload_header"]
        )
        widgets_visibility["fileupload_header_note"] = (
            not widgets_visibility["fileupload_header_note"]
        )
        widgets_visibility["upload_and_set"] = not widgets_visibility[
            "upload_and_set"
        ]
        widgets_visibility["Image1"] = not widgets_visibility["Image1"]
        widgets_visibility["pixel_size"] = not widgets_visibility["pixel_size"]
        widgets_visibility["background_intensity"] = not widgets_visibility[
            "background_intensity"
        ]
        widgets_visibility["blur_sigma"] = not widgets_visibility["blur_sigma"]
        widgets_visibility["intensity_threshold"] = not widgets_visibility[
            "intensity_threshold"
        ]
        widgets_visibility["detection_method"] = not widgets_visibility[
            "detection_method"
        ]
        widgets_visibility["Image2"] = not widgets_visibility[
            "Image2"
        ]
        widgets_visibility["max_elevation"] = not widgets_visibility[
            "max_elevation"
        ]
        widgets_visibility["min_distance_nm"] = not widgets_visibility[
            "min_distance_nm"
        ]
        widgets_visibility["npositions"] = not widgets_visibility[
            "npositions"
        ]
        widgets_visibility["random"] = not widgets_visibility["random"]
        update_widgets_visibility(sample_gui, widgets_visibility)

    widgets_visibility = {}
    _unstyle_widgets(sample_gui, widgets_visibility)
    update_widgets_visibility(sample_gui, widgets_visibility)
    sample_gui["select_sample_parameters"].on_click(
        select_virtual_sample_parameters
    )
    sample_gui["advanced_parameters"].on_click(toggle_advanced_parameters)
    sample_gui["upload_and_set"].on_click(upload_and_set)
    sample_gui["update_sample_parameters"].on_click(update_parameters)
    #widgets_visibility["select_sample_parameters"] = False
    update_parameters(True)
    select_virtual_sample_parameters(
        True
    )  # Initialize with default parameters
    toggle_advanced_parameters(
        True
    )  # Initialize with advanced parameters hidden
    return sample_gui


def ui_select_modality(experiment):
    """
    Create a widget for selecting and previewing imaging modalities.

    Parameters
    ----------
    experiment : ExperimentParametrisation
        The experiment object containing modality configuration.

    Returns
    -------
    EZInput
        Widget for modality selection and preview.
    """
    modalities_default = copy.copy(experiment.example_modalities)
    #imager, preview_experiment = build_virtual_microscope(
    #    multimodal=modalities_default
    #)
    #preview_experiment = copy.deepcopy(experiment)
    xy_zoom_in = 0.5
    experiment.clear_modalities()
    for mod_names in modalities_default:
        experiment.add_modality(modality_name=mod_names, save=True)
    experiment.build(modules=["imager"])
    modality_gui = EZInput(title="Modality selection")

    # Widget group tags for visibility control
    psf_tags = ["lateral_resolution_nm", "axial_resolution_nm"]
    loc_tags = ["simulate_localistations", "nlocalisations", "precision_model"]
    fixed_precision_tags = ["lateral_precision", "axial_precision"]
    photon_limited_tags = [
        "photon_limited_help",
        "detection_psf_sigma_nm",
        "camera_pixelsize_nm",
        "background_photons",
        "excess_noise_factor",
    ]

    modality_gui.add_label(None, "Current modalities list:")
    modality_gui.add_HTML("message", "No modalities selected yet.")

    def update_message():
        text = ""
        for mod_name, params in experiment.imaging_modalities.items():
            text += f" <b>{mod_name}. </b>"
        modality_gui["message"].value = text

    def add_modality(b):
        selected_modality = modality_gui["modality"].value
        if selected_modality == "All":
            for mod_names in modalities_default[
                0 : len(modalities_default) - 1
            ]:
                experiment.add_modality(modality_name=mod_names, save=True)
        else:
            experiment.add_modality(modality_name=selected_modality)
        update_message()

    def update_modality_params(b):
        selected_modality = modality_gui["modality"].value
        pixelsize_nm = modality_gui["pixelsize_nm"].value
        lateral_resolution_nm = modality_gui["lateral_resolution_nm"].value
        axial_resolution_nm = modality_gui["axial_resolution_nm"].value
        psf_voxel_nm = modality_gui["psf_voxel_nm"].value
        simulate_localistations = modality_gui["simulate_localistations"].value
        lateral_precision = modality_gui["lateral_precision"].value
        axial_precision = modality_gui["axial_precision"].value
        nlocalisations = modality_gui["nlocalisations"].value
        if selected_modality != "All":
            experiment.update_modality(
                modality_name=selected_modality,
                pixelsize_nm=pixelsize_nm,
                lateral_resolution_nm=lateral_resolution_nm,
                axial_resolution_nm=axial_resolution_nm,
                psf_voxel_nm=psf_voxel_nm,
                simulate_localistations=simulate_localistations,
                lateral_precision=lateral_precision,
                axial_precision=axial_precision,
                nlocalisations=nlocalisations,
                depth_of_field_nm=modality_gui["psf_depth"].value,
                precision_model=modality_gui["precision_model"].value,
                detection_psf_sigma_nm=modality_gui["detection_psf_sigma_nm"].value,
                camera_pixelsize_nm=modality_gui["camera_pixelsize_nm"].value,
                background_photons=modality_gui["background_photons"].value,
                excess_noise_factor=modality_gui["excess_noise_factor"].value,
            )
            update_message()
            update_plot(None)

    def remove_modality(b):
        selected_modality = modality_gui["modality"].value
        if selected_modality == "All":
            for mod_names in modalities_default[
                0 : len(modalities_default) - 1
            ]:
                experiment.update_modality(
                    modality_name=mod_names, remove=True
                )
        if selected_modality in experiment.imaging_modalities:
            experiment.update_modality(
                modality_name=selected_modality, remove=True
            )
        else:
            print(f"Modality {selected_modality} not found.")
        update_message()

    def select_modalities(b):
        with io.capture_output() as captured:
            experiment.build(modules=["imager"])
        b1.disabled = True
        b2.disabled = True
        modality_gui["select_modalities"].disabled = True
        modality_gui["modality"].disabled = True

    def _is_smlm_modality(mod_name):
        """Return True if modality uses localisation rendering (SMLM-type)."""
        if mod_name == "All":
            return False
        if mod_name in experiment.imaging_modalities:
            info = experiment.imaging_modalities[mod_name]
        elif mod_name in experiment.local_modalities_parameters:
            info = experiment.local_modalities_parameters[mod_name]
        else:
            return False
        emitters = info.get("emitters")
        if emitters is None:
            return False
        return emitters.get("lateral_precision") is not None

    def set_group_visibility(advanced_open):
        """Show the PSF, localisation and precision widgets that apply to the modality."""
        is_smlm = _is_smlm_modality(modality_gui["modality"].value)
        photon_limited = modality_gui["precision_model"].value == "photon_limited"
        # localisations are not convolved with the PSF: PSF widths apply to other modalities
        for tag in psf_tags:
            widgets_visibility[tag] = advanced_open and not is_smlm
        for tag in loc_tags:
            widgets_visibility[tag] = advanced_open and is_smlm
        for tag in fixed_precision_tags:
            widgets_visibility[tag] = advanced_open and is_smlm and not photon_limited
        for tag in photon_limited_tags:
            widgets_visibility[tag] = advanced_open and is_smlm and photon_limited
        update_widgets_visibility(modality_gui, widgets_visibility)

    def on_precision_model_change(change):
        set_group_visibility(widgets_visibility.get("pixelsize_nm", False))

    def update_plot(change):
        mod_name = modality_gui["modality"].value

        if mod_name != "All":
            if mod_name not in experiment.imaging_modalities:
                info = experiment.local_modalities_parameters[mod_name]
            else:
                info = experiment.imaging_modalities[mod_name]
            psf_stack = experiment.imager.get_modality_psf_stack(
                mod_name
            )
            psf_shape = psf_stack.shape
            half_xy = int(psf_shape[0] / 2)
            half_z = int(psf_shape[2] / 2)
            psf_stack = psf_stack[
                half_xy
                - int(half_xy * xy_zoom_in) : half_xy
                + int(half_xy * xy_zoom_in),
                half_xy
                - int(half_xy * xy_zoom_in) : half_xy
                + int(half_xy * xy_zoom_in),
                :,
            ]
            dimension_plane = modality_gui["dimension_slice"].value
            if dimension_plane == "YZ":
                dimension = 0
            elif dimension_plane == "XZ":
                dimension = 1
            elif dimension_plane == "XY":
                dimension = 2
            # mod info
            pixelsize = info["detector"]["pixelsize"]
            pixelsize_nm = pixelsize * 1000
            modality_gui["pixelsize_nm"].value = int(pixelsize_nm)
            psf_voxel = np.array(info["psf_params"]["voxelsize"])
            psf_sd = np.array(info["psf_params"]["std_devs"])
            psf_depth = info["psf_params"]["depth"] * psf_voxel[0]
            s1 = "Detector pixelsize (nm): " + str(pixelsize_nm)
            psf_sd_metric = np.multiply(psf_voxel, psf_sd)
            s2 = "PSF sd (nm): " + str(psf_sd_metric)
            modality_gui["lateral_resolution_nm"].value = psf_sd_metric[0]
            modality_gui["axial_resolution_nm"].value = psf_sd_metric[2]
            s3 = "Depth of field (nm): " + str(psf_depth)
            modality_gui["psf_depth"].value = psf_depth
            modality_gui["psf_voxel_nm"].value = int(psf_voxel[0])
            s4 = "PSF preview (on a 1x1 µm field of view)"
            modality_gui["modality_info"].value = (
                "<b>"
                + s4
                + "</b><br>"
            )
            lateral_precision = info["emitters"]["lateral_precision"]
            axial_precision = info["emitters"]["axial_precision"]
            nlocalisations = info["emitters"]["nlocalisations"]
            if lateral_precision is not None and axial_precision is not None and nlocalisations is not None:
                modality_gui["simulate_localistations"].value = True
                modality_gui["lateral_precision"].value = lateral_precision
                modality_gui["axial_precision"].value = axial_precision
                modality_gui["nlocalisations"].value = nlocalisations
            else:
                modality_gui["simulate_localistations"].value = False
            emitters = info["emitters"]
            modality_gui["precision_model"].value = (
                emitters.get("precision_model") or "fixed"
            )
            for tag, default in photon_limited_defaults.items():
                value = emitters.get(tag)
                modality_gui[tag].value = default if value is None else value

            # If advanced params are currently open, refresh PSF/localisation group visibility
            if widgets_visibility.get("pixelsize_nm", False):
                set_group_visibility(True)

            modality_gui["preview_modality"].clear_output()
            with modality_gui["preview_modality"]:
                display(
                    slider_normalised(
                        psf_stack,
                        dimension=dimension,
                        cbar=False,
                    )
                )

    modality_gui.add_dropdown(
        "modality",
        description="Modality",
        options=modalities_default,
        on_change=update_plot,
    )
    b1 = widgets.Button(
        description="Add Modality",
        layout=widgets.Layout(width="50%"),
        icon="fa-plus",
    )
    b2 = widgets.Button(
        description="Remove Modality",
        layout=widgets.Layout(width="50%"),
        icon="fa-minus",
    )
    b3 = widgets.Button(
        description="Update modality parameters",
        style={"button_color": "#4985b7d9"},
        layout=widgets.Layout(width="100%"),
        icon="fa-wrench",
    )
    modality_gui.add_custom_widget(
        "add_remove", widgets.HBox, children=[b1, b2]
    )
    select_modalities_button = widgets.Button(
        description="Select modalities and update virtual microscope",
        style={"button_color": "#4daf4ac7"},
        layout=widgets.Layout(width="100%"),
        icon="fa-check",
    )
    button_toggle_advanced_parameters = widgets.Button(
        description="Toggle advanced parameters",
        layout=widgets.Layout(width="100%"),
        icon="eye-slash",
    )
    ### Advanced parameters
    modality_gui.add_custom_widget(
        "toggle_advanced_parameters",
        widgets.HBox,
        children=[button_toggle_advanced_parameters],
    )
    modality_gui.add_bounded_int_text(
        tag="pixelsize_nm",
        description="Pixel size (nm)",
        value=100,
        vmin=0,
        vmax=1000,
        step=1,
        style={"description_width": "initial"},
    )
    modality_gui.add_bounded_float_text(
        tag="lateral_resolution_nm",
        description="PSFσ in XY (nm)",
        value=0.01,
        vmin=0,
        vmax=1000,
        step=0.01,
        style={"description_width": "initial"},
    )
    modality_gui.add_bounded_float_text(
        tag="axial_resolution_nm",
        description="PSFσ in Z (nm)",
        value=0.01,
        vmin=0,
        vmax=1000,
        step=0.01,
        style={"description_width": "initial"},
    )
    modality_gui.add_int_slider(
        "psf_depth",
        description="Depth of field (nm)",
        min=10,
        max=1000,
        step=10,
        value=100,
        continuous_update=False,
        style={"description_width": "initial"},
    )
    modality_gui.add_bounded_int_text(
        tag="psf_voxel_nm",
        description="PSF sampling rate (nm)",
        value=10,
        vmin=1,
        vmax=1000,
        step=1,
        style={"description_width": "initial"},
    )
    ### advanced params for locs
    modality_gui.add_checkbox(
        tag="simulate_localistations",
        description = "Simulate localisations",
        value=False,
        style={"description_width": "initial"},
    )
    modality_gui.add_bounded_float_text(
        tag="lateral_precision",
        description="Lateral Precision for localisations (nm)",
        value=0,
        vmin=0,
        vmax=1000,
        step=0.01,
        style={"description_width": "initial"},
    )
    modality_gui.add_bounded_float_text(
        tag="axial_precision",
        description="Axial Precision for localisations (nm)",
        value=0,
        vmin=0,
        vmax=1000,
        step=0.01,
        style={"description_width": "initial"},
    )
    modality_gui.add_bounded_int_text(
        tag="nlocalisations",
        description="Number of localisations per emitter",
        value=10,
        vmin=1,
        vmax=1000,
        step=1,
        style={"description_width": "initial"},
    )
    modality_gui.add_dropdown(
        "precision_model",
        description="Localisation precision",
        options=["fixed", "photon_limited"],
        value="fixed",
        on_change=on_precision_model_change,
        remember_value=False,
        style={"description_width": "initial"},
    )
    modality_gui.add_HTML(
        "photon_limited_help",
        "The lateral precision follows from the photons per localisation "
        "(Mortensen et al., 2010): the photon yield of the fluorophore per "
        "second times the exposure time, set with the acquisition parameters "
        "(e.g. AF647, 100,000 photons/s, and 10 ms: 1,000 photons). "
        "The axial precision is 2.5 times the lateral.",
    )
    # defaults of the SMLM modality in VLab4Mic
    photon_limited_defaults = {
        "detection_psf_sigma_nm": 100,
        "camera_pixelsize_nm": 100,
        "background_photons": 10,
        "excess_noise_factor": 1,
    }
    modality_gui.add_bounded_float_text(
        tag="detection_psf_sigma_nm",
        description="Detection PSFσ of the raw frames (nm)",
        value=photon_limited_defaults["detection_psf_sigma_nm"],
        vmin=1,
        vmax=1000,
        step=1,
        style={"description_width": "initial"},
    )
    modality_gui.add_bounded_float_text(
        tag="camera_pixelsize_nm",
        description="Camera pixel size in the sample (nm)",
        value=photon_limited_defaults["camera_pixelsize_nm"],
        vmin=1,
        vmax=1000,
        step=1,
        style={"description_width": "initial"},
    )
    modality_gui.add_bounded_float_text(
        tag="background_photons",
        description="Background photons per camera pixel",
        value=photon_limited_defaults["background_photons"],
        vmin=0,
        vmax=100000,
        step=1,
        style={"description_width": "initial"},
    )
    modality_gui.add_dropdown(
        "excess_noise_factor",
        description="Camera",
        options=[("sCMOS (excess noise 1)", 1), ("EMCCD (excess noise 2)", 2)],
        value=photon_limited_defaults["excess_noise_factor"],
        remember_value=False,
        style={"description_width": "initial"},
    )
    modality_gui.add_custom_widget(
        "update_modality_params",
        widgets.HBox,
        children=[
            b3,
        ],
    )
    button_toggle_preview = widgets.Button(
        description="Preview PSF",
        layout=widgets.Layout(width="100%"),
        icon="eye-slash",
    )
    modality_gui.add_custom_widget(
        "select_modalities", widgets.HBox, children=[select_modalities_button]
    )
    modality_gui.add_custom_widget(
        "toggle_preview", widgets.HBox, children=[button_toggle_preview]
    )
    modality_gui.add_HTML("modality_info", "")
    modality_gui.add_custom_widget(
        "dimension_slice",
        widgets.ToggleButtons,
        options=["XY", "XZ", "YZ"],
        value="XY",
        on_change=update_plot,
        style={"description_width": "initial"},
        description="Plane of view: ",
    )
    modality_gui.add_output(
        "preview_modality",
        description="Preview of selected modality",
        style={"description_width": "initial"},
    )

    def toggle_preview(b):
        widgets_visibility["modality_info"] = not widgets_visibility[
            "modality_info"
        ]
        widgets_visibility["dimension_slice"] = not widgets_visibility[
            "dimension_slice"
        ]
        widgets_visibility["preview_modality"] = not widgets_visibility[
            "preview_modality"
        ]   
        update_widgets_visibility(modality_gui, widgets_visibility)

    def toggle_advanced_parameters(b):
        advanced_open = not widgets_visibility["pixelsize_nm"]  # target state after toggle

        # Common: always toggle with advanced panel
        widgets_visibility["pixelsize_nm"] = advanced_open
        widgets_visibility["psf_voxel_nm"] = advanced_open
        widgets_visibility["psf_depth"] = advanced_open
        widgets_visibility["update_modality_params"] = advanced_open
        set_group_visibility(advanced_open)

    widgets_visibility = {}
    _unstyle_widgets(modality_gui, widgets_visibility)
    modality_gui["dimension_slice"].style = dict(description_width="initial")
    b1.on_click(add_modality)
    b2.on_click(remove_modality)
    select_modalities_button.on_click(select_modalities)
    button_toggle_advanced_parameters.on_click(toggle_advanced_parameters)
    b3.on_click(update_modality_params)
    button_toggle_preview.on_click(toggle_preview)
    toggle_preview(True)  # Initialize with default visibility
    toggle_advanced_parameters(True)  # Initialize with default visibility
    update_message()
    update_plot(True)
    return modality_gui


def ui_run_experiment(experiment):
    """
    Create a widget for running the experiment and saving results.

    Parameters
    ----------
    experiment : ExperimentParametrisation
        The experiment object to run and save.

    Returns
    -------
    EZInput
        Widget for running the experiment and saving results.
    """
    run_gui = EZInput(title="Run experiment")

    # experiment.build(modules=["imager",])
    def run_simulation(b):

        run_gui["message"].value = "Running simulation..."
        run_gui["Acquire"].disabled = True
        sav_dir = run_gui["saving_directory"].value
        if sav_dir is not None:
            experiment.output_directory = sav_dir
            save = True
        experiment.experiment_id = run_gui["experiment_name"].value
        with io.capture_output() as captured:
            output = experiment.run_simulation(save=save)
        #run_gui.save_settings()
        if output is None:
            run_gui["message"].value = (
                "Simulation failed. Make sure all parameters are set correctly."
            )
        else:
            run_gui["message"].value = "Simulation completed successfully."
            run_gui["Acquire"].disabled = False

    experiment_info = experiment.current_settings(
        as_string=True, newline="<br>"
    )
    run_gui.add_HTML("experiment_info", experiment_info)
    run_gui.add_label(None, "Set experiment name")
    run_gui.add_text_area(
        "experiment_name", value="Exp_name", remember_value=True
    )
    run_gui.add_label(None, "Set saving directory")
    run_gui.elements["saving_directory"] = FileChooser(
        experiment.output_directory,
        title="<b>Select output directory</b>",
        show_hidden=False,
        select_default=True,
        show_only_dirs=False,
    )
    run_gui.add_HTML("message", "", style=dict(font_weight="bold"))
    run_gui.elements["Acquire"] = widgets.Button(
        description="Run Simulation",
        icon=select_icon,
        style={"button_color": select_colour}
    )
    run_gui["Acquire"].on_click(run_simulation)

    # ========== Run Replicates Section ==========
    run_gui.add_HTML("replicates_header", "<b>Run multiple independent realisations</b>")
    run_gui.add_int_slider(
        "n_replicates",
        description="Number of realisations:",
        min=2, max=100, value=10,
        continuous_update=False,
        style={"description_width": "initial"},
    )
    run_gui.add_bounded_int_text(
        "replicate_seed",
        description="Random seed (0 = not reproducible):",
        vmin=0, vmax=2**31 - 1, value=0,
        style={"description_width": "initial"},
    )
    run_gui.add_int_slider(
        "n_examples",
        description="Examples to show:",
        min=1, max=10, value=4,
        continuous_update=False,
        style={"description_width": "initial"},
    )
    run_gui.add_checkbox(
        "stack_images",
        description="Stack realisations in one file per modality",
        value=True,
    )
    run_gui.add_HTML("replicates_message", "", style=dict(font_weight="bold"))
    run_gui.add_output("replicates_output")

    def run_replicates_callback(b):
        seed = run_gui["replicate_seed"].value or None     # 0 → None (not reproducible)
        experiment.random_seed = seed
        experiment._seed_generator = None                  # reset child-seed generator

        n = run_gui["n_replicates"].value
        n_show = min(run_gui["n_examples"].value, n)
        run_gui["replicates_message"].value = f"Running {n} realisations..."
        run_replicates_button.disabled = True

        try:
            sav_dir = run_gui["saving_directory"].value
            if sav_dir is not None:
                experiment.output_directory = sav_dir
            name = run_gui["experiment_name"].value
            experiment.experiment_id = name
            with io.capture_output():
                # writes the images, parameters and positions of every replicate
                results = experiment.run_replicates(
                    n_replicates=n,
                    export_directory=experiment.output_directory,
                    name=name,
                    stack_images=run_gui["stack_images"].value,
                )
            out_dir = experiment.replicates_directory

            modalities = list(experiment.imaging_modalities)
            fig, axes = plt.subplots(
                len(modalities), n_show,
                figsize=(1.7 * n_show, 1.8 * len(modalities)),
                squeeze=False,
            )
            for r, modality in enumerate(modalities):
                for k in range(n_show):
                    img = np.asarray(results[k]["images"][modality]["ch0"])
                    if img.ndim == 3:
                        img = img.sum(axis=0)
                    axes[r, k].imshow(img, cmap="magma")
                    axes[r, k].set_xticks([])
                    axes[r, k].set_yticks([])
                axes[r, 0].set_ylabel(modality, fontsize=9)

            plt.tight_layout()
            run_gui["replicates_output"].clear_output()
            with run_gui["replicates_output"]:
                plt.show()

            run_gui["replicates_message"].value = (
                f"✅ {n} realisations completed in {', '.join(modalities)}. "
                f"Saved to {out_dir}"
            )
        except Exception as e:
            run_gui["replicates_message"].value = f"⚠️ {e}"
        finally:
            run_replicates_button.disabled = False

    run_replicates_button = widgets.Button(
        description="Run Replicates",
        icon=select_icon,
        style={"button_color": select_colour},
    )
    run_replicates_button.on_click(run_replicates_callback)
    run_gui.elements["run_replicates_button"] = run_replicates_button

    return run_gui
