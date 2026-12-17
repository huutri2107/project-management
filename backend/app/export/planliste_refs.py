"""Translate DOCUMENTLIST references without touching text, external links or other tabs."""

import re
from dataclasses import dataclass

from openpyxl.formula.tokenizer import Tokenizer, TokenizerError
from openpyxl.utils import column_index_from_string, get_column_letter

from app.projects import LAST_SEND_COLUMN, SHEET_NAME

_COORD = re.compile(r"(\$?)([A-Za-z]{1,3})(\$?)([1-9]\d*)$")
_ROWS = re.compile(r"(\$?)([1-9]\d*)$")
_COLUMNS = re.compile(r"(\$?)([A-Za-z]{1,3})$")


@dataclass
class References:
    # Original sheet coordinates -> output coordinates, including spacers and footer.
    rows: dict[int, int]
    last: int
    delta: int
    extra: int
    boundary: int = LAST_SEND_COLUMN

    def row(self, number: int) -> int:
        if number > self.last:
            return min(1048576, number + self.delta)
        return self.rows.get(number, number)

    def col(self, number: int) -> int:
        # Insert before the final send column, preserving its right-hand border.
        return min(16384, number + self.extra) if number >= self.boundary else number

    def derives_from_drawing(self, text: str, source: int) -> bool:
        """Only copy formulas that depend on this drawing's own data.

        Copying a company sequence (e.g. MAX(...)+1) would renumber later IDs.
        """
        try:
            tokens = Tokenizer("=" + text).items
        except TokenizerError:
            return False
        found = False
        for token in tokens:
            if token.type != "OPERAND" or token.subtype != "RANGE":
                continue
            prefix, bang, address = token.value.rpartition("!")
            if bang and prefix.strip("'").upper() != SHEET_NAME:
                return False
            for part in address.split(":"):
                match = _COORD.fullmatch(part)
                if not match or match[3] or int(match[4]) != source:
                    return False
                if column_index_from_string(match[2]) > self.boundary:
                    return False
                found = True
        return found

    def reference(self, value: str, *, local: bool = True, origin: int = 0, target: int = 0) -> str:
        prefix, bang, address = value.rpartition("!")
        if bang:
            if prefix.strip("'").upper() != SHEET_NAME:
                return value
        elif not local:
            return value

        parts = address.split(":")
        if len(parts) > 2:
            return value
        result = []
        for part in parts:
            match = _COORD.fullmatch(part)
            if match:
                ac, letters, ar, digits = match.groups()
            elif len(parts) == 2 and (match := _ROWS.fullmatch(part)):
                ac, letters = "", ""
                ar, digits = match.groups()
            elif len(parts) == 2 and (match := _COLUMNS.fullmatch(part)):
                ac, letters = match.groups()
                ar, digits = "", ""
            else:
                return value
            if letters:
                col = column_index_from_string(letters)
                if col > 16384:
                    return value
                letters = get_column_letter(self.col(col))
            if digits:
                row = int(digits)
                new = self.row(row)
                # A running sequence such as MAX($BD$122:BD123)+1 must end on
                # the preceding line, including when a new line is inserted.
                if origin and not ar:
                    if row == origin or (row == origin - 1 and len(parts) == 2 and result):
                        new = target + row - origin
                digits = str(new)
            result.append(ac + letters + ar + digits)
        return prefix + bang + ":".join(result)

    def formula(self, text: str, *, local: bool = True, origin: int = 0, target: int = 0) -> str:
        if not text or (not local and SHEET_NAME not in text.upper()):
            return text
        try:
            tokens = Tokenizer("=" + text).items
        except TokenizerError:
            # Preserve syntax newer than openpyxl's tokenizer.
            return text
        return "".join(
            self.reference(t.value, local=local, origin=origin, target=target)
            if t.type == "OPERAND" and t.subtype == "RANGE" else t.value
            for t in tokens
        )
