# Shelf

A small library catalogue you run from the command line.

## Running it locally

Needs Python 3.10 or later and nothing else. From this folder:

```sh
python3 shelf.py list              # every book
python3 shelf.py search <words>    # books whose title contains the words
python3 shelf.py isbn <isbn>       # one book, by ISBN (hyphens are fine)
python3 shelf.py --version
```

The catalogue is `books.json`.
