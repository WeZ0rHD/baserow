import json
from typing import List, Type

from baserow.contrib.database.api.export.serializers import (
    BaseExporterOptionsSerializer,
    JsonExporterOptionsSerializer,
)
from baserow.contrib.database.export.file_writer import FileWriter, QuerysetSerializer
from baserow.contrib.database.export.registries import TableExporter
from baserow.contrib.database.export.table_exporters.utils import build_headers
from baserow.contrib.database.views.view_types import GridViewType


class JsonTableExporter(TableExporter):
    type = "json"

    @property
    def option_serializer_class(self) -> Type[BaseExporterOptionsSerializer]:
        return JsonExporterOptionsSerializer

    @property
    def can_export_table(self) -> bool:
        return True

    @property
    def supported_views(self) -> List[str]:
        return [GridViewType.type]

    @property
    def file_extension(self) -> str:
        return ".json"

    @property
    def queryset_serializer_class(self):
        return JsonQuerysetSerializer


class JsonQuerysetSerializer(QuerysetSerializer):
    can_handle_rich_value = True

    def __init__(self, queryset, ordered_field_objects):
        super().__init__(queryset, ordered_field_objects)
        self.headers = build_headers(ordered_field_objects)

    def write_to_file(self, file_writer: FileWriter, export_charset="utf-8", **kwargs):
        """
        Writes the queryset to the provided file as a JSON array of objects. The
        keys of each object are the human readable field names of the table.

        :param file_writer: The file writer to use to do the writing.
        :param export_charset: The charset to write to the file using.
        """

        display_names = list(self.headers.values())
        is_first = [True]

        file_writer.write("[", encoding=export_charset)

        def write_row(row, _):
            data = {}
            for index, field_serializer in enumerate(self.field_serializers):
                _, _, field_human_value = field_serializer(row)
                data[display_names[index]] = field_human_value

            prefix = "" if is_first[0] else ","
            is_first[0] = False
            file_writer.write(
                prefix + json.dumps(data, ensure_ascii=False, default=str),
                encoding=export_charset,
            )

        file_writer.write_rows(self.queryset, write_row)
        file_writer.write("]", encoding=export_charset)
