import csv
from datetime import date
from enum import Enum
from io import BytesIO, StringIO

from fastapi.responses import Response
from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE


XLSX_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def csv_value(value):
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def excel_value(sheet, value):
    if isinstance(value, Enum):
        value = value.value
    if isinstance(value, str):
        # Write user-entered text literally, including strings beginning with "=".
        cell = WriteOnlyCell(sheet, value=ILLEGAL_CHARACTERS_RE.sub("", value))
        cell.data_type = "s"
        return cell
    return value


def download_report(report_type, file_format, columns, rows):
    if file_format == "csv":
        output = StringIO(newline="")
        writer = csv.writer(output)
        writer.writerow(columns)
        writer.writerows([csv_value(value) for value in row] for row in rows)
        content = output.getvalue()
        media_type = "text/csv"
    else:
        workbook = Workbook(write_only=True)
        sheet = workbook.create_sheet(report_type)
        sheet.append(columns)
        for row in rows:
            sheet.append([excel_value(sheet, value) for value in row])
        output = BytesIO()
        workbook.save(output)
        content = output.getvalue()
        media_type = XLSX_MEDIA_TYPE
    filename = f"stockflow_{report_type}_{date.today().isoformat()}.{file_format}"
    return Response(content, media_type=media_type,
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})
