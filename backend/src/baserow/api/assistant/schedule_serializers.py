from rest_framework import serializers

from baserow.core.models import AssistantSchedule


class AssistantScheduleSerializer(serializers.ModelSerializer):
    class Meta:
        model = AssistantSchedule
        fields = (
            "id",
            "name",
            "prompt",
            "model",
            "interval_minutes",
            "enabled",
            "next_run_at",
            "last_run_at",
            "last_status",
            "last_result",
            "created_on",
        )


class AssistantScheduleListQuerySerializer(serializers.Serializer):
    workspace_id = serializers.IntegerField()


class AssistantScheduleCreateSerializer(serializers.Serializer):
    workspace_id = serializers.IntegerField()
    name = serializers.CharField(required=True, allow_blank=True)
    prompt = serializers.CharField(required=True, allow_blank=True)
    model = serializers.CharField(
        required=False,
        allow_blank=True,
        allow_null=True,
        max_length=191,
        default="",
    )
    interval_minutes = serializers.IntegerField(required=False, default=1440)
    enabled = serializers.BooleanField(required=False, default=True)


class AssistantScheduleUpdateSerializer(serializers.Serializer):
    name = serializers.CharField(required=False, allow_blank=True)
    prompt = serializers.CharField(required=False, allow_blank=True)
    model = serializers.CharField(
        required=False,
        allow_blank=True,
        allow_null=True,
        max_length=191,
    )
    interval_minutes = serializers.IntegerField(required=False)
    enabled = serializers.BooleanField(required=False)
