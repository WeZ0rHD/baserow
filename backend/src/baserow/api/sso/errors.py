from rest_framework.status import HTTP_400_BAD_REQUEST

ERROR_SSO_LOGIN_FAILED = (
    "ERROR_SSO_LOGIN_FAILED",
    HTTP_400_BAD_REQUEST,
    "The single sign-on login failed: {e}",
)
