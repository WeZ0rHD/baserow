from rest_framework import serializers


class SSOAuthorizeQuerySerializer(serializers.Serializer):
    redirect_uri = serializers.URLField(
        required=True,
        help_text="The URI the identity provider redirects back to.",
    )


class SSOCallbackSerializer(serializers.Serializer):
    code = serializers.CharField(
        required=True,
        help_text="The authorization code returned by the identity provider.",
    )
    state = serializers.CharField(
        required=True,
        help_text="The state returned by the authorize endpoint.",
    )
    redirect_uri = serializers.URLField(
        required=True,
        help_text="The same redirect URI as the one used during authorization.",
    )
