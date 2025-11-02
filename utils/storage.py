import ujson as json
import os


def file_exists(filename):
    try:
        return (os.stat(filename)[0] & 0x4000) == 0
    except OSError:
        return False


def save_json(filepath, data):
    with open(filepath, "w") as f:
        json.dump(data, f)
        f.flush()


def load_json(filepath):
    with open(filepath, "r") as handle:
        return json.load(handle)
