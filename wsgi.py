"""WSGI entry point for PythonAnywhere and other production hosts."""

import os

import sys



ROOT = os.path.dirname(os.path.abspath(__file__))

if ROOT not in sys.path:

    sys.path.insert(0, ROOT)



from app import app as application, init_production



init_production(application)

