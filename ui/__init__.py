def key_labels(bindings, *actions):
    return ' '.join(bindings[action].upper() for action in actions)
