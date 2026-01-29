# coding: utf-8
import os

from aworld.utils import import_packages

import_packages(["dotenv"])
from dotenv import load_dotenv

sucess = load_dotenv()
if not sucess:
    load_dotenv(os.path.join(os.getcwd(), '.env'))
