API
---

Domain datatypes
================

.. autonamedtuple:: conflowgen.ContainerFlowAdjustedToVehicleType

.. autoclass:: conflowgen.ContainerLength
    :members:

.. autonamedtuple:: conflowgen.ContainersTransportedByTruck

.. autonamedtuple:: conflowgen.ContainerVolumeByVehicleType

.. autonamedtuple:: conflowgen.ContainerVolumeFromOriginToDestination

.. autonamedtuple:: conflowgen.HinterlandModalSplit

.. autoclass:: conflowgen.ModeOfTransport
    :members:

.. autonamedtuple:: conflowgen.OutboundUsedAndMaximumCapacity
    :members:

.. autonamedtuple:: conflowgen.RequiredAndMaximumCapacityComparison

.. autoclass:: conflowgen.StorageRequirement
    :members:

.. autoclass:: conflowgen.TimeSeriesComparisonData
    :members:

.. autonamedtuple:: conflowgen.TransshipmentAndHinterlandSplit

.. autonamedtuple:: conflowgen.UsedYardCapacityOverTime

.. autonamedtuple:: conflowgen.VehicleIdentifier


Setting up ConFlowGen
=====================

.. autoclass:: conflowgen.DatabaseChooser
    :members:

.. autoclass:: conflowgen.NoCurrentConnectionException

.. autoclass:: conflowgen.DatabaseType
    :members:

.. autoclass:: conflowgen.SqliteDatabaseIsMissingException

.. autoclass:: conflowgen.SqliteDatabaseAlreadyExistsException

.. autoclass:: conflowgen.AmbiguousParameterException

.. autoclass:: conflowgen.PostgresConnectionConfig
    :members:

.. autoclass:: conflowgen.PostgresDatabaseIsMissingException

.. autoclass:: conflowgen.PostgresDatabaseAlreadyExistsException

.. autoclass:: conflowgen.PostgresDriverNotInstalledException

.. autoclass:: conflowgen.InvalidPostgresIdentifierException

.. autofunction:: conflowgen.setup_logger

Setting input data
==================

With the following classes, the schedules, input values and input distributions are set.
These are all required for generating the synthetic data.

.. autoclass:: conflowgen.ContainerFlowGenerationManager
    :members:

.. autoclass:: conflowgen.DuplicatedContainerFlowGenerationPropertiesEntryException

.. autoclass:: conflowgen.InvalidTimeRangeException

.. autoclass:: conflowgen.MinimumNotStrictlySmallerThanMaximumException

.. autoclass:: conflowgen.ContainerLengthDistributionManager
    :members:

.. autoclass:: conflowgen.StorageRequirementDistributionManager
    :members:

.. autoclass:: conflowgen.ContainerWeightDistributionManager
    :members:

.. autoclass:: conflowgen.MissingContainerWeightDistributionEntryException

.. autoclass:: conflowgen.ModeOfTransportDistributionManager
    :members:

.. autoclass:: conflowgen.ContainerDwellTimeDistributionManager
    :members:

.. autoclass:: conflowgen.ContainerDwellTimeCouldNotBeCastedException

.. autoclass:: conflowgen.PortCallManager
    :members:

.. autoclass:: conflowgen.ScheduleIsNotUniqueException

.. autoclass:: conflowgen.TruckArrivalDistributionManager
    :members:

Generating previews
===================

.. autoclass:: conflowgen.ContainerFlowByVehicleTypePreview
    :members:

.. autoclass:: conflowgen.ContainerFlowByVehicleTypePreviewReport
    :members:

.. autoclass:: conflowgen.InboundAndOutboundVehicleCapacityPreview
    :members:

.. autoclass:: conflowgen.InboundAndOutboundVehicleCapacityPreviewReport
    :members:

.. autoclass:: conflowgen.ModalSplitPreview
    :members:

.. autoclass:: conflowgen.ModalSplitPreviewReport
    :members:

.. autoclass:: conflowgen.QuaySideThroughputPreview
    :members:

.. autoclass:: conflowgen.QuaySideThroughputPreviewReport
    :members:

.. autofunction:: conflowgen.run_all_previews

.. autoclass:: conflowgen.VehicleCapacityExceededPreview
    :members:

.. autoclass:: conflowgen.VehicleCapacityUtilizationOnOutboundJourneyPreviewReport
    :members:

.. autoclass:: conflowgen.RailGateThroughputPreview
    :members:

.. autoclass:: conflowgen.RailGateThroughputPreviewReport
    :members:

.. autoclass:: conflowgen.TerminalThroughputPreview
    :members:

.. autoclass:: conflowgen.TerminalThroughputPreviewReport
    :members:

.. autoclass:: conflowgen.TruckGateThroughputPreview
    :members:

.. autoclass:: conflowgen.TruckGateThroughputPreviewReport
    :members:

.. autoclass:: conflowgen.YardCapacityPreview
    :members:

.. autoclass:: conflowgen.YardCapacityPreviewReport
    :members:

.. autoclass:: conflowgen.YardThroughputPreview
    :members:

.. autoclass:: conflowgen.YardThroughputPreviewReport
    :members:


Running analyses
================

.. autoclass:: conflowgen.ContainerDwellTimeAnalysis
    :members:

.. autoclass:: conflowgen.ContainerDwellTimeAnalysisReport
    :members:

.. autoclass:: conflowgen.ContainerFlowAdjustmentByVehicleTypeAnalysis
    :members:

.. autoclass:: conflowgen.ContainerFlowAdjustmentByVehicleTypeAnalysisReport
    :members:

.. autoclass:: conflowgen.ContainerFlowVehicleTypeAdjustmentPerVehicleAnalysis
    :members:

.. autoclass:: conflowgen.ContainerFlowVehicleTypeAdjustmentPerVehicleAnalysisReport
    :members:

.. autoclass:: conflowgen.ContainerFlowAdjustmentByVehicleTypeAnalysisSummary
    :members:

.. autoclass:: conflowgen.ContainerFlowAdjustmentByVehicleTypeAnalysisSummaryReport
    :members:

.. autoclass:: conflowgen.ContainerFlowByVehicleInstanceAnalysis
    :members:

.. autoclass:: conflowgen.ContainerFlowByVehicleInstanceAnalysisReport
    :members:

.. autoclass:: conflowgen.ContainerFlowByVehicleTypeAnalysis
    :members:

.. autoclass:: conflowgen.ContainerFlowByVehicleTypeAnalysisReport
    :members:

.. autoclass:: conflowgen.InboundAndOutboundVehicleCapacityAnalysis
    :members:

.. autoclass:: conflowgen.InboundAndOutboundVehicleCapacityAnalysisReport
    :members:

.. autoclass:: conflowgen.OutboundToInboundVehicleCapacityUtilizationAnalysis
    :members:

.. autoclass:: conflowgen.OutboundToInboundVehicleCapacityUtilizationAnalysisReport
    :members:

.. autoclass:: conflowgen.UnsupportedPlotTypeException

.. autoclass:: conflowgen.ModalSplitAnalysis
    :members:

.. autoclass:: conflowgen.ModalSplitAnalysisReport
    :members:

.. autoclass:: conflowgen.QuaySideThroughputAnalysis
    :members:

.. autoclass:: conflowgen.QuaySideThroughputAnalysisReport
    :members:

.. autofunction:: conflowgen.run_all_analyses

.. autoclass:: conflowgen.RailGateThroughputAnalysis
    :members:

.. autoclass:: conflowgen.RailGateThroughputAnalysisReport
    :members:

.. autoclass:: conflowgen.TerminalThroughputAnalysis
    :members:

.. autoclass:: conflowgen.TerminalThroughputAnalysisReport
    :members:

.. autoclass:: conflowgen.TruckGateThroughputAnalysis
    :members:

.. autoclass:: conflowgen.TruckGateThroughputAnalysisReport
    :members:

.. autoclass:: conflowgen.YardCapacityAnalysis
    :members:

.. autoclass:: conflowgen.YardCapacityAnalysisReport
    :members:

.. autoclass:: conflowgen.YardThroughputAnalysis
    :members:

.. autoclass:: conflowgen.YardThroughputAnalysisReport
    :members:

Running comparisons
===================

Comparisons align the expected values calculated by previews with the actual values obtained by analyses.
The reports reconstruct previews from the currently stored schedules and input distributions and compare them
with the generated container flow in the selected database.

.. autofunction:: conflowgen.run_all_comparisons

.. autoclass:: conflowgen.QuaySideThroughputComparison
    :members: get_comparison
    :inherited-members:

.. autoclass:: conflowgen.QuaySideThroughputComparisonReport
    :members: report_description, get_report_as_text, get_report_as_graph, show_report_as_graph
    :inherited-members: AbstractReport

.. autoclass:: conflowgen.TruckGateThroughputComparison
    :members: get_comparison
    :inherited-members:

.. autoclass:: conflowgen.TruckGateThroughputComparisonReport
    :members: report_description, get_report_as_text, get_report_as_graph, show_report_as_graph
    :inherited-members: AbstractReport

.. autoclass:: conflowgen.RailGateThroughputComparison
    :members: get_comparison
    :inherited-members:

.. autoclass:: conflowgen.RailGateThroughputComparisonReport
    :members: report_description, get_report_as_text, get_report_as_graph, show_report_as_graph
    :inherited-members: AbstractReport

.. autoclass:: conflowgen.YardCapacityComparison
    :members: get_comparison
    :inherited-members:

.. autoclass:: conflowgen.YardCapacityComparisonReport
    :members: report_description, get_report_as_text, get_report_as_graph, show_report_as_graph
    :inherited-members: AbstractReport

.. autoclass:: conflowgen.YardThroughputComparison
    :members: get_comparison
    :inherited-members:

.. autoclass:: conflowgen.YardThroughputComparisonReport
    :members: report_description, get_report_as_text, get_report_as_graph, show_report_as_graph
    :inherited-members: AbstractReport

Using distributions
===================

Most of the distributions in ConFlowGen are discrete distributions and are just reflected by classic Python
dictionaries where the key refers to the element to be drawn and the value is the probability.
In some cases, such as container dwell times, continuous distributions are required.

.. autoclass:: conflowgen.ContinuousDistribution
    :members:

.. autoclass:: conflowgen.ContainerDwellTimeDistributionInterface
    :members:

.. autoclass:: conflowgen.SamplerExhaustedException

.. autoclass:: conflowgen.InvalidDistributionSliceException

Working with reports
====================

When working with :func:`.run_all_previews`, :func:`.run_all_analyses`, or :func:`.run_all_comparisons`,
there is some common functionality.
If you wish to add another markup language besides plaintext and markdown for these lists of reports,
you can define them here and pass them as parameters to the aforementioned functions.

.. autoclass:: conflowgen.PdfReportExporter
    :members:

.. autoclass:: conflowgen.DisplayAsMarkdown
    :members:

.. autoclass:: conflowgen.DisplayAsMarkupLanguage
    :members:

.. autoclass:: conflowgen.DisplayAsPlainText
    :members:

.. autoclass:: conflowgen.DataSummariesCache
    :members:

Exporting data
==============

.. autoclass:: conflowgen.ExportContainerFlowManager
    :members:

.. autoclass:: conflowgen.ExportOnlyAllowedToNotExistingFolderException

.. autoclass:: conflowgen.CastingException

.. autoclass:: conflowgen.ExportFileFormat
    :members:
