from contextlib import contextmanager
import json
import sqlite3

from .contracts import Record
from .summary import status


class Conflict(ValueError):
    pass


class Archive:
    def __init__(self, location=None):
        self.db = sqlite3.connect(location or ':memory:',isolation_level=None,timeout=10)
        self.db.execute('CREATE TABLE IF NOT EXISTS campaigns(run TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, document TEXT NOT NULL)')

    def close(self):
        self.db.close()

    @contextmanager
    def transaction(self):
        self.db.execute('BEGIN IMMEDIATE')
        try:
            yield
        except BaseException:
            self.db.rollback()
            raise
        else:
            self.db.commit()

    def saved(self,id_):
        row = self.db.execute('SELECT fingerprint,document FROM campaigns WHERE run=?',(id_,)).fetchone()
        return Record.from_row(row) if row else None

    def read(self,id_):
        row = self.saved(id_)
        return row.state if row else None

    def separate(self,id_,fingerprint,assemble):
        with self.transaction():
            row = self.saved(id_)
            if row:
                if row.fingerprint != fingerprint:
                    raise Conflict('different order retains the same run identifier')
                return row.state,True
            prepared = assemble()
            self.db.execute('INSERT INTO campaigns VALUES (?,?,?)',(id_,fingerprint,json.dumps(prepared)))
            return prepared,False

    def update(self,id_,apply):
        with self.transaction():
            item = self.read(id_)
            if item is None:
                return None
            result = apply(item)
            self.db.execute('UPDATE campaigns SET document=? WHERE run=?',(json.dumps(item),id_))
            return result

    def catalog(self,after,limit):
        rows = self.db.execute('SELECT run FROM campaigns WHERE run>? ORDER BY run LIMIT ?', (after,limit+1)).fetchall()
        identifiers = [row[0] for row in rows[:limit]]
        return {'runs':identifiers,'next_after':identifiers[-1] if len(rows)>limit else None}

    def summary(self):
        rows = self.db.execute('SELECT fingerprint,document FROM campaigns ORDER BY run')
        return status(rows)
