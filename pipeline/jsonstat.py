"""Reader for the JSON-stat answers of THL's statistics cubes.

THL sends the cells sometimes as a list and sometimes as a dictionary that
leaves the empty cells out, and the numbers as text. An empty cell is always
None here, never zero: the two mean different things.
"""

from errors import SourceError

EMPTY = {"", ".", "..", "...", "-"}


class JsonStatError(SourceError):
    """The answer is not what the reader expects."""


def number(cell):
    """The number in one cell, or None when the cell is empty."""
    if cell is None:
        return None
    text = str(cell)
    for space in (" ", "\u00a0", "\u202f"):
        text = text.replace(space, "")
    if text in EMPTY:
        return None
    try:
        value = float(text.replace(",", "."))
    except ValueError:
        raise JsonStatError(f"not a number: {cell!r}") from None
    return int(value) if value.is_integer() else value


class Cube:
    """One answer: its dimensions, their members, and the cells."""

    def __init__(self, answer):
        dataset = answer.get("dataset", answer) if isinstance(answer, dict) else None
        if not isinstance(dataset, dict) or "dimension" not in dataset or "value" not in dataset:
            raise JsonStatError("the answer holds no dataset")
        dimension = dataset["dimension"]
        self.dims = list(dataset.get("id") or dimension.get("id") or [])
        self.sizes = list(dataset.get("size") or dimension.get("size") or [])
        if not self.dims or len(self.dims) != len(self.sizes):
            raise JsonStatError("the dimensions and their sizes do not match")
        self._members = {}
        self._place = {}
        for dim, size in zip(self.dims, self.sizes):
            category = dimension[dim]["category"]
            index = category.get("index") or {code: 0 for code in category.get("label", {})}
            if isinstance(index, list):
                index = {code: i for i, code in enumerate(index)}
            labels = category.get("label", {})
            ordered = sorted(index, key=index.get)
            if len(ordered) != size:
                raise JsonStatError(f"dimension {dim} has {len(ordered)} members, not {size}")
            self._members[dim] = [(code, labels.get(code, code)) for code in ordered]
            self._place[dim] = index
        self._cells = dataset["value"]
        cells = 1
        for size in self.sizes:
            cells *= size
        if isinstance(self._cells, list) and len(self._cells) != cells:
            raise JsonStatError(f"{len(self._cells)} cells, not {cells}")

    def members(self, dim):
        """The (code, label) pairs of a dimension, in their own order."""
        if dim not in self._members:
            raise JsonStatError(f"no dimension {dim}")
        return self._members[dim]

    def cell(self, **codes):
        """The number in the cell with these codes, one for each dimension."""
        position = 0
        for dim, size in zip(self.dims, self.sizes):
            try:
                position = position * size + self._place[dim][codes[dim]]
            except KeyError:
                raise JsonStatError(f"no member {codes.get(dim)!r} in {dim}") from None
        if isinstance(self._cells, dict):
            return number(self._cells.get(str(position)))
        return number(self._cells[position])
