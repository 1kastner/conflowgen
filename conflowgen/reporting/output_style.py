import abc
import re
from collections.abc import Callable
from textwrap import dedent, fill


def _remove_unnecessary_spaces(text):
    return dedent(text).strip()


class DisplayAsMarkupLanguage(abc.ABC):
    """
    This is the abstract class new markup language definitions can derive from.
    """

    #: The table format that reports use when they are displayed in this style, e.g., ``"psql"`` for plain text and
    #: ``"github"`` for Markdown. Custom markup languages can overwrite this attribute.
    table_format: str = "psql"

    def __init__(self, display_func: Callable):
        """
        Args:
            display_func: The function that is invoked to display the text
        """
        self.display_func = display_func

    @abc.abstractmethod
    def display_headline(self, text: str, level: int) -> None:
        """
        Args:
            text: The text of the headline
            level: The level of the headline, 1 being the upmost headline. The number of levels depends on the markup
                language.
        """

    @abc.abstractmethod
    def display_verbatim(self, text: str) -> None:
        """
        Args:
            text: The text of the verbatim block (shown as-is)
        """

    @abc.abstractmethod
    def display_explanation(self, text: str) -> None:
        """
        Args:
            text: The text of an explanatory text (shown in normal font, wrapped if required).
                  Different paragraphs are separated by repeated invocations of this method.
        """


class DisplayAsPlainText(DisplayAsMarkupLanguage):
    """
    With this style, the output is simply returned in a plain manner.
    This is, e.g., helpful when logging the text.
    """

    DESIRED_LINE_LENGTH = 80  # doc: The console width used for wrapping output to new lines. This is not mandatory.

    def display_headline(self, text: str, level: int = -1) -> None:
        """
        Args:
            text: The text of the headline. The level of the headline is not supported for the plaintext mode.
        """
        self.display_func("\n" + text + "\n")

    def display_verbatim(self, text: str) -> None:
        self.display_func(text)

    def display_explanation(self, text: str) -> None:
        text = fill(_remove_unnecessary_spaces(text), width=self.DESIRED_LINE_LENGTH)
        self.display_func(text)


class DisplayAsMarkdown(DisplayAsMarkupLanguage):
    """
    With this style, the output is set in Markdown.
    This is, e.g., helpful when showing the output in Jupyter Notebooks.
    """

    #: Reports are handed over as Markdown tables so that they are rendered, e.g., in Jupyter Notebooks.
    table_format = "github"

    def display_headline(self, text: str, level: int = 4) -> None:
        self.display_func("#" * level + " " + text + "\n")

    @staticmethod
    def _remove_table_borders(text: str) -> str:
        """The tabulate library draws borders such as "+-----+" above and below GitHub-flavored Markdown tables.
        Such borders are not part of the pipe table syntax and confuse Markdown parsers: pandoc, e.g., turns a
        border that is separated from the table into an empty table and merges a trailing border with the
        following text. This is, e.g., relevant for the reports where explanatory lines such as
        "(rounding errors might exist)" are placed directly after the table.
        Borders are removed instead of being kept in place because they are not needed for rendering the table.
        """
        return "\n".join(
            line
            for line in text.split("\n")
            if not re.fullmatch(r"\s*\+[+-]+\+\s*", line)
        )

    @staticmethod
    def _separate_tables_with_blank_lines(text: str) -> str:
        """Markdown tables are only recognized as tables when they are preceded and followed by a blank line.
        Otherwise, the table lines are treated as part of the surrounding paragraph and the raw table formatting
        (e.g., the pipes) becomes visible.
        This is, e.g., relevant for the reports where explanatory lines such as "(all numbers are reported in TEU)"
        are placed directly before the table and "(rounding errors might exist)" directly after it.
        Blank lines that already exist are kept.
        """
        lines = text.split("\n")
        result: list[str] = []
        for line in lines:
            is_table_line = line.lstrip().startswith("|")
            previous_line = result[-1] if result else ""
            previous_line_is_table_line = previous_line.lstrip().startswith("|")
            if is_table_line and not result:
                result.extend(["", ""])
            if is_table_line and not previous_line_is_table_line and previous_line.strip():
                result.append("")
            if line.strip() and not is_table_line and previous_line_is_table_line:
                result.append("")
            result.append(line)
        if result and result[-1].lstrip().startswith("|"):
            result.extend(["", ""])
        elif len(result) > 1 and not result[-1] and result[-2].lstrip().startswith("|"):
            result.append("")
        return "\n".join(result)

    def display_verbatim(self, text: str) -> None:
        if any(line.lstrip().startswith("|") for line in text.split("\n")):
            # The text contains a Markdown table (e.g., created by the tabulate library with the table format
            # "github"), so it is handed over as-is instead of being wrapped into a verbatim block. This way, the
            # table is rendered instead of being shown in its plain text form. Beforehand, the borders drawn by
            # the tabulate library around the table are removed and, where needed, blank lines are added around
            # the table so that Markdown parsers actually recognize the table.
            text = self._remove_table_borders(text)
            self.display_func(self._separate_tables_with_blank_lines(text))
            return
        self.display_func("\n```\n" + text + "\n```\n")

    def display_explanation(self, text: str) -> None:
        self.display_func(_remove_unnecessary_spaces(text))
