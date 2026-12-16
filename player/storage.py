"""Atomic JSON saves with a single previous, validated generation."""
import json
import os
import tempfile
import uuid


def _replace(path, raw):
    """Keep the original in place until the complete replacement is on disk."""
    temp = tempfile.NamedTemporaryFile(dir=path.parent, prefix=path.stem + '-',
                                       suffix='.tmp', delete=False)
    try:
        with temp:
            temp.write(raw)
            temp.flush()
            os.fsync(temp.fileno())
        os.replace(temp.name, path)
    finally:
        try:
            os.unlink(temp.name)
        except FileNotFoundError:
            pass


def _invalid_constant(value):
    raise ValueError(f'Invalid number {value}')


def decode(raw, validate):
    try:
        value = json.loads(raw.decode('utf-8-sig'), parse_constant=_invalid_constant)
        validate(value)
        return value
    except (AttributeError, KeyError, TypeError, RecursionError, OverflowError) as error:
        raise ValueError('Invalid save data') from error


def load(path, validate, label, notify=None, alternate=None):
    """Read-only recovery. Intentionally removed files start a new journey."""
    try:
        return decode(path.read_bytes(), validate)
    except FileNotFoundError:
        return None
    except ValueError as error:
        if alternate:
            try:
                replacement = alternate()
            except (FileNotFoundError, ValueError):
                replacement = None
            if replacement is not None:
                if notify:
                    notify(f'{label} hersteld uit de personagelijst.')
                return replacement
        try:
            replacement = decode(path.with_name(path.name + '.bak').read_bytes(), validate)
        except (FileNotFoundError, ValueError):
            raise ValueError(f'{label} beschadigd. Bewaar saves/{path.name} voor herstel.') from error
        if notify:
            notify(f'{label} hersteld uit de vorige opslag.')
        return replacement


def write(path, data, validate=None):
    """Never promote a damaged file to backup or rotate on an unchanged save."""
    try:
        raw = json.dumps(data, indent=2, allow_nan=False).encode('utf-8')
    except (TypeError, RecursionError, OverflowError) as error:
        raise ValueError('Invalid save data') from error
    if validate:
        # Check the serialized representation without mutating the caller.
        current = decode(raw, validate)
        try:
            previous = path.read_bytes()
        except FileNotFoundError:
            pass
        else:
            if previous == raw:
                return
            try:
                old = decode(previous, validate)
            except ValueError:
                # Preserve all original bytes, including unreadable encodings.
                destination = path.with_name(path.name + '.corrupt-' + uuid.uuid4().hex)
            else:
                if old == current:
                    return
                destination = path.with_name(path.name + '.bak')
            _replace(destination, previous)
    path.parent.mkdir(parents=True, exist_ok=True)
    _replace(path, raw)
