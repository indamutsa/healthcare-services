"""Code shipped inside every registered model artifact.

The package name is deliberately unique: it is copied next to the model and put
on the serving process path, so it must not collide with serving's own modules.
"""
