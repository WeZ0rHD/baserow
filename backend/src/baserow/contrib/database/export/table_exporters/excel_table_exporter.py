import json
from io import BytesIO
from typing import List, Type

from openpyxl import Workbook

from baserow.contrib.database.api.export.serializers import (
    BaseExporterOptionsSerializer,
    ExcelExporterOptionsSerializer,
)
from baserow.contrib.database.export.file_writer import FileWriter, QuerysetSerializer
from baserow.contrib.database.export.registries import TableExporter
from baserow.contrib.database.export.table_exporters.utils import build_headers
from baserow.contrib.database.views.view_types import GridViewType


class ExcelTableExporter(TableExporter):
    type = "excel"

    @property
    def option_serializer_class(self) -> Type[BaseExporterOptionsSerializer]:
        return ExcelExporterOptionsSerializer

    @property
    def can_export_table(self) -> bool:
        return True

    @property
    def supported_views(self) -> List[str]:
        return [GridViewType.type]

    @property
    def file_extension(self) -> str:
        return ".xlsx"

    @property
    def queryset_serializer_class(self):
        return ExcelQuerysetSerializer


class ExcelQuerysetSerializer(QuerysetSerializer):
    can_handle_rich_value = True

    def __init__(self, queryset, ordered_field_objects):
        super().__init__(queryset, ordered_field_objects)
        self.headers = build_headers(ordered_field_objects)

    def write_to_file(self, file_writer: FileWriter, export_charset="utf-8", **kwargs):
        """
        Writes the queryset to the provided file as an xlsx workbook. The first
        row contains the human readable field names.

        :param file_writer: The file writer to use to do the writing.
        :param export_charset: Unused, the xlsx format is always UTF-8.
        """

        workbook = Workbook()
        worksheet = workbook.active
        worksheet.title = "Export"
        worksheet.append(list(self.headers.values()))

        def write_row(row, _):
            values = []
            for field_serializer in self.field_serializers:
                _, _, field_human_value = field_serializer(row)
                if isinstance(field_human_value, (list, dict)):
                    field_human_value = json.dumps(
                        field_human_value, ensure_ascii=False, default=str
                    )
                values.append(field_human_value)
            worksheet.append(values)

        file_writer.write_rows(self.queryset, write_row)

        buffer = BytesIO()
        workbook.save(buffer)
        file_writer.write_bytes(buffer.getvalue())
