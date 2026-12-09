import argparse
import json
import sqlite3
import sys

from .archive.contracts import Damaged
from .archive.service import Archive, Conflict
from .lab import Lab
from .protocol import Invalid, frames, parse


def serve(lab,stream,sink):
    for index,wire in frames(stream):
        try:
            result = {'ok':True,**lab.process(parse(wire))}
        except Invalid as error:
            result = {'ok':False,'error':'invalid_order','detail':str(error)}
        except Conflict as error:
            result = {'ok':False,'error':'campaign_conflict','detail':str(error)}
        except (sqlite3.Error,Damaged):
            result = {'ok':False,'error':'archive_error','detail':'archive operation failed'}
        sink.write(json.dumps({'line':index,**result},separators=(',',':'))+'\n')
        sink.flush()


def main(command=None):
    parser = argparse.ArgumentParser(description='Compare disjoint physical ceramic coupon cohorts.')
    parser.add_argument('--archive',help='SQLite archive across lab sessions')
    configuration = parser.parse_args(command)
    try:
        archive = Archive(configuration.archive)
    except sqlite3.Error as error:
        parser.exit(2,f'archive is unavailable: {error}\n')
    try:
        serve(Lab(archive),sys.stdin.buffer,sys.stdout)
    finally:
        archive.close()


if __name__ == '__main__':
    main()
