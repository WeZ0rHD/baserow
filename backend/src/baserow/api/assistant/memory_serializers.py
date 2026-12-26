from rest_framework import serializers

from baserow.core.models import AssistantDocument, AssistantMemory


class AssistantMemorySerializer(serializers.ModelSerializer):
    class Meta:
        model = AssistantMemory
        fields = ("id", "content", "source", "created_on")


class AssistantMemoryQuerySerializer(serializers.Serializer):
    workspace_id = serializers.IntegerField()


class AssistantMemoryCreateSerializer(serializers.Serializer):
    workspace_id = serializers.IntegerField()
    content = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        trim_whitespace=False,
    )


class AssistantDocumentSerializer(serializers.ModelSerializer):
    chunks_count = serializers.SerializerMethodField()

    class Meta:
        model = AssistantDocument
        fields = ("id", "name", "chunks_count", "created_on")

    def get_chunks_count(self, obj) -> int:
        annotated = getattr(obj, "chunks_count", None)
        if annotated is not None:
            return annotated
        return obj.chunks.count()


class AssistantDocumentQuerySerializer(serializers.Serializer):
    workspace_id = serializers.IntegerField()


class AssistantDocumentUploadSerializer(serializers.Serializer):
    workspace_id = serializers.IntegerField()
    file = serializers.FileField()
