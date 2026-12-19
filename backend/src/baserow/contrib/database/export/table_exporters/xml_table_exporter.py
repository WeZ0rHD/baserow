import json
import re
from typing import List, Type
from xml.sax.saxutils import escape

from baserow.contrib.database.api.export.serializers import (
    BaseExporterOptionsSerializer,
    XmlExporterOptionsSerializer,
)
from baserow.contrib.database.export.file_writer import FileWriter, QuerysetSerializer
from baserow.contrib.database.export.registries import TableExporter
from baserow.contrib.database.views.view_types import GridViewType


class XmlTableExporter(TableExporter):
    type = "xml"

    @property
    def option_serializer_class(self) -> Type[BaseExporterOptionsSerializer]:
        return XmlExporterOptionsSerializer

    @property
    def can_export_table(self) -> bool:
        return True

    @property
    def supported_views(self) -> List[str]:
        return [GridViewType.type]

    @property
    def file_extension(self) -> str:
        return ".xml"

    @property
    def queryset_serializer_class(self):
        return XmlQuerysetSerializer


class XmlQuerysetSerializer(QuerysetSerializer):
    can_handle_rich_value = True

    def _tag_name(self, name: str) -> str:
        """
        Converts an arbitrary name into a valid XML tag name.
        """

        tag = re.sub(r"[^A-Za-z0-9_.-]", "_", str(name))
        if not tag or tag[0].isdigit() or tag[0] in ".-":
            tag = f"field_{tag}"
        return tag

    def write_to_file(
        self,
        file_writer: FileWriter,
        export_charset="utf-8",
        xml_root_tag="table",
        **kwargs,
    ):
        """
        Writes the queryset to the provided file as an XML document. Each row is
        wrapped in a `row` element and each field is a child element named after
        the field's human readable name.

        :param file_writer: The file writer to use to do the writing.
        :param export_charset: The charset to write to the file using.
        :param xml_root_tag: The name of the root element of the document.
        """

        root_tag = self._tag_name(xml_root_tag)

        file_writer.write(
            f'<?xml version="1.0" encoding="{export_charset}"?>\n<{root_tag}>',
            encoding=export_charset,
        )

        def write_row(row, _):
            parts = []
            for field_serializer in self.field_serializers:
                _, field_human_name, field_human_value = field_serializer(row)
                tag = self._tag_name(field_human_name)
                if isinstance(field_human_value, (list, dict)):
                    field_human_value = json.dumps(
                        field_human_value, ensure_ascii=False, default=str
                    )
                parts.append(
                    f"<{tag}>{escape(str(field_human_value))}</{tag}>"
                )
            file_writer.write(
                "<row>" + "".join(parts) + "</row>", encoding=export_charset
            )

        file_writer.write_rows(self.queryset, write_row)
        file_writer.write(f"</{root_tag}>", encoding=export_charset)
