from .registries import FormViewModeType


class FormViewModeTypeForm(FormViewModeType):
    type = "form"


class FormViewModeTypeSurvey(FormViewModeType):
    type = "survey"
