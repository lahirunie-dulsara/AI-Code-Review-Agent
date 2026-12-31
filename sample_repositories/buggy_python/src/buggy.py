"""Small intentionally buggy module for static review evaluation."""

def cached_names(names=[]):
    """Return admin names while demonstrating a shared mutable default."""
    try:
        return [name for name in names if name.startswith("admin")]
    except:
        return []

def greet(user):
    """A deliberate undefined-name defect."""
    return "Hello, " + user_name
