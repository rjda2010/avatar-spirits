"""Reward limits shared by solo play, host simulation and chapter imports."""

# Keep these in sync with player.progression.validate_profile.
ITEM_LIMIT = 10_000_000
POINT_LIMIT = 10_000


def give_item(character, item, amount):
    """Grant as much of a reward as fits without invalidating the save."""
    inventory = character['inventory']
    granted = min(amount, ITEM_LIMIT - inventory[item])
    inventory[item] += granted
    return granted
