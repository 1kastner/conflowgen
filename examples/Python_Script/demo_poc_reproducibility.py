"""
Demo Proof of Concept (PoC) - Reproducibility Check
===================================================

This demo is based on ``demo_poc.py`` and verifies that ConFlowGen generates reproducible
container flows: generating the same scenario twice with the same seed must produce identical
output. The script generates the container flow twice (the second time with ``overwrite=True``),
exports both results to CSV, and finally compares the CSV files of both runs.

Note that the scenario dates are fixed instead of using ``datetime.datetime.now()`` as in
``demo_poc.py`` so that both generations operate on exactly the same input.
"""

import datetime
import filecmp
import os.path

try:
    import conflowgen

    install_dir = os.path.abspath(os.path.join(conflowgen.__file__, os.path.pardir))
    print(
        f"Importing ConFlowGen version {conflowgen.__version__} installed at {install_dir}."
    )
except ImportError:
    print("Please first install ConFlowGen, e.g. with conda or pip")
    raise


this_dir = os.path.dirname(__file__)

# Start logging
logger = conflowgen.setup_logger()
logger.info(__doc__)

# The seed used for both generations - using the same seed must yield identical results
seed = 42

# Pick database
database_chooser = conflowgen.DatabaseChooser(
    sqlite_databases_directory=os.path.join(this_dir, "databases")
)
demo_file_name = "demo_poc_reproducibility.sqlite"
database_chooser.create_new_sqlite_database(
    demo_file_name, assume_tas=True, overwrite=True
)


# Set settings (with fixed dates for comparability of both runs)
container_flow_generation_manager = conflowgen.ContainerFlowGenerationManager()
container_flow_generation_manager.set_properties(
    name="Demo file reproducibility check",
    start_date=datetime.date(2021, 7, 1),
    end_date=datetime.date(2021, 7, 1) + datetime.timedelta(days=21),
)

port_call_manager = conflowgen.PortCallManager()

# Add vehicles that frequently visit the terminal.
feeder_service_name = "LX050"
logger.info("Add feeder service '%s' to database", feeder_service_name)
port_call_manager.add_service_that_calls_terminal(
    vehicle_type=conflowgen.ModeOfTransport.feeder,
    service_name=feeder_service_name,
    vehicle_arrives_at=datetime.date(2021, 7, 9),
    vehicle_arrives_at_time=datetime.time(11),
    average_vehicle_capacity=800,
    average_inbound_container_volume=100,
    next_destinations=[
        ("DEBRV", 0.4),  # 40% of the containers (in boxes) go here...
        ("RULED", 0.6),  # and the other 60% of the containers (in boxes) go here.
    ],
)

train_service_name = "JR03A"
logger.info("Add train service '%s' to database", train_service_name)
port_call_manager.add_service_that_calls_terminal(
    vehicle_type=conflowgen.ModeOfTransport.train,
    service_name=train_service_name,
    vehicle_arrives_at=datetime.date(2021, 7, 12),
    vehicle_arrives_at_time=datetime.time(17),
    average_vehicle_capacity=90,
    average_inbound_container_volume=90,
    next_destinations=None,  # Here we don't have containers that need to be grouped by destination
)

deep_sea_service_name = "LX050"
logger.info("Add deep sea vessel service '%s' to database", deep_sea_service_name)
port_call_manager.add_service_that_calls_terminal(
    vehicle_type=conflowgen.ModeOfTransport.deep_sea_vessel,
    service_name=deep_sea_service_name,
    vehicle_arrives_at=datetime.date(2021, 7, 10),
    vehicle_arrives_at_time=datetime.time(19),
    average_vehicle_capacity=16000,
    average_inbound_container_volume=150,  # for faster demo
    next_destinations=[
        ("ZADUR", 0.3),  # 30% of the containers (in boxes) go here...
        ("CNSHG", 0.7),  # and the other 70% of the containers (in boxes) go here.
    ],
)

###
# Now, all schedules and input distributions are set up - no further inputs are required
###

export_container_flow_manager = conflowgen.ExportContainerFlowManager()
export_folder_base_name = (
    "demo-poc-reproducibility--"
    + str(datetime.datetime.now()).replace(":", "-").replace(" ", "--").split(".")[0]
)
path_to_export_folder = os.path.join(this_dir, "export")

logger.info("First generation with seed %s.", seed)
container_flow_generation_manager.generate(overwrite=True, seed=seed)
first_run_folder_name = export_folder_base_name + "--run1"
logger.info("Export first run to folder '%s'...", first_run_folder_name)
export_container_flow_manager.export(
    folder_name=first_run_folder_name,
    path_to_export_folder=path_to_export_folder,
    file_format=conflowgen.ExportFileFormat.csv,
)

logger.info("Second generation with overwriting and the same seed %s.", seed)
container_flow_generation_manager.generate(overwrite=True, seed=seed)
second_run_folder_name = export_folder_base_name + "--run2"
logger.info("Export second run to folder '%s'...", second_run_folder_name)
export_container_flow_manager.export(
    folder_name=second_run_folder_name,
    path_to_export_folder=path_to_export_folder,
    file_format=conflowgen.ExportFileFormat.csv,
)

logger.info("Compare the CSV files of both runs...")
path_to_first_run = os.path.join(path_to_export_folder, first_run_folder_name)
path_to_second_run = os.path.join(path_to_export_folder, second_run_folder_name)
csv_file_names = sorted(
    file_name
    for file_name in os.listdir(path_to_first_run)
    if file_name.endswith(".csv")
)
different_file_names = [
    file_name
    for file_name in csv_file_names
    if not filecmp.cmp(
        os.path.join(path_to_first_run, file_name),
        os.path.join(path_to_second_run, file_name),
        shallow=False,
    )
]
for file_name in csv_file_names:
    if file_name in different_file_names:
        logger.error("File '%s' differs between both runs.", file_name)
    else:
        logger.info("File '%s' is identical in both runs.", file_name)

if different_file_names:
    raise RuntimeError(
        f"Reproducibility check failed: {len(different_file_names)} of {len(csv_file_names)} "
        f"CSV files differ between both runs: {different_file_names}"
    )
logger.info(
    "Reproducibility check succeeded: all %s CSV files are identical in both runs.",
    len(csv_file_names),
)

# Gracefully close everything
database_chooser.close_current_connection()
logger.info("ConFlowGen %s from %s was used.", conflowgen.__version__, conflowgen.__file__)
logger.info("Demo 'demo_poc_reproducibility' finished successfully.")
