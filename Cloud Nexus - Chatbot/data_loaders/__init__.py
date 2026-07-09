# Data loaders package initializer
from .json_loader import load_employee_json, load_team_directory
# Alias for backward compatibility; load_company_json was previously expected
load_company_json = load_employee_json
from .pdf_loader import load_pdf_document

__all__ = ["load_employee_json", "load_company_json", "load_pdf_document"]
