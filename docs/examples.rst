Examples
--------


Spreadsheet interface
^^^^^^^^^^^^^^^^^^^^^

ConFlowGen also provides a spreadsheet interface for editing input distributions and scheduled vehicle services in an
Excel-compatible workbook. Open a command line interface of your choice. Create a spreadsheet by typing
``conflowgen create_input_spreadsheet <path-to-filename>.xlsx``,
edit its worksheets, and pass it to ``conflowgen create_container_flow <path-to-filename>.xlsx`` to generate
container-flow data. Pass ``--overwrite`` to replace existing output files. The workbook includes five example
scheduled services. After generation, run ``conflowgen create_comparisons <path-to-filename>.sqlite`` to create
``<path-to-filename>_comparisons.pdf``, comparing newly calculated previews with generated data without regenerating
containers. Time-series comparisons calculate an additional period at each end, including events outside the selected
date range; preview values in those periods are estimates based on the input schedules and distributions.
For setup and worksheet details, see the
`Spreadsheet Interface README <https://github.com/1kastner/conflowgen/blob/main/examples/Spreadsheet_Interface/Readme.md>`_.

Scripting and Simulation integration
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

For having a look at further examples, please visit
https://github.com/1kastner/conflowgen/tree/main/examples.
You can download the files by the default means of GitHub - either by cloning the repository or by using the option to
download the whole repository as a ZIP file.
