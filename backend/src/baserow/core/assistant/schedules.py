import logging
from datetime import timedelta

from django.utils import timezone

from baserow.core.assistant.service import KumaError, KumaProviderError, KumaService
from baserow.core.exceptions import UserNotInWorkspace
from baserow.core.models import (
    AssistantChatMessage,
    AssistantSchedule,
    Workspace,
    WorkspaceUser,
)

logger = logging.getLogger(__name__)


class KumaScheduleError(KumaError):
    """Base error raised by the Kuma assistant schedules service."""


class KumaScheduleNotFound(KumaScheduleError):
    """Raised when a schedule does not exist for the user and workspace."""


class KumaScheduleValidationError(KumaScheduleError):
    """Raised when a schedule payload is invalid."""


class KumaScheduleService:
    """
    CRUD and execution service for scheduled Kuma assistant prompts.
    Each user can only manage their own schedules within a workspace.
    """

    DEFAULT_INTERVAL_MINUTES = 1440
    MIN_INTERVAL_MINUTES = 15
    MAX_INTERVAL_MINUTES = 10080
    MAX_NAME_LENGTH = 255
    MAX_MODEL_LENGTH = 191
    MAX_RESULT_LENGTH = 4000

    def check_access(self, user, workspace: Workspace):
        if not WorkspaceUser.objects.filter(workspace=workspace, user=user).exists():
            raise UserNotInWorkspace()

    def _clean_name(self, value) -> str:
        name = str(value).strip() if value is not None else ""
        if not name:
            raise KumaScheduleValidationError(
                "The schedule name cannot be empty."
            )
        if len(name) > self.MAX_NAME_LENGTH:
            raise KumaScheduleValidationError(
                f"The schedule name must be at most {self.MAX_NAME_LENGTH} "
                "characters."
            )
        return name

    def _clean_prompt(self, value) -> str:
        prompt = str(value).strip() if value is not None else ""
        if not prompt:
            raise KumaScheduleValidationError(
                "The schedule prompt cannot be empty."
            )
        return prompt

    def _clean_model(self, value) -> str:
        model = str(value).strip() if value is not None else ""
        if len(model) > self.MAX_MODEL_LENGTH:
            raise KumaScheduleValidationError(
                f"The model name must be at most {self.MAX_MODEL_LENGTH} "
                "characters."
            )
        return model

    def _clean_interval(self, value) -> int:
        if isinstance(value, bool) or not isinstance(value, int):
            raise KumaScheduleValidationError(
                "The interval must be an integer number of minutes."
            )
        if (
            value < self.MIN_INTERVAL_MINUTES
            or value > self.MAX_INTERVAL_MINUTES
        ):
            raise KumaScheduleValidationError(
                f"The interval must be between {self.MIN_INTERVAL_MINUTES} and "
                f"{self.MAX_INTERVAL_MINUTES} minutes."
            )
        return value

    def list_schedules(self, user, workspace: Workspace):
        self.check_access(user, workspace)
        return AssistantSchedule.objects.filter(
            user=user, workspace=workspace
        ).order_by("-id")

    def get_schedule(self, user, workspace: Workspace, schedule_id: int):
        self.check_access(user, workspace)
        try:
            return AssistantSchedule.objects.get(
                id=schedule_id, user=user, workspace=workspace
            )
        except AssistantSchedule.DoesNotExist as exc:
            raise KumaScheduleNotFound() from exc

    def get_schedule_for_user(self, user, schedule_id: int) -> AssistantSchedule:
        try:
            schedule = AssistantSchedule.objects.select_related("workspace").get(
                id=schedule_id, user=user
            )
        except AssistantSchedule.DoesNotExist as exc:
            raise KumaScheduleNotFound() from exc
        self.check_access(user, schedule.workspace)
        return schedule

    def create_schedule(self, user, workspace: Workspace, data: dict):
        self.check_access(user, workspace)
        name = self._clean_name(data.get("name"))
        prompt = self._clean_prompt(data.get("prompt"))
        model = self._clean_model(data.get("model"))
        interval_minutes = self._clean_interval(
            data.get("interval_minutes", self.DEFAULT_INTERVAL_MINUTES)
        )
        enabled = bool(data.get("enabled", True))
        now = timezone.now()
        return AssistantSchedule.objects.create(
            user=user,
            workspace=workspace,
            name=name,
            prompt=prompt,
            model=model,
            interval_minutes=interval_minutes,
            enabled=enabled,
            next_run_at=now + timedelta(minutes=interval_minutes),
        )

    def update_schedule(self, user, schedule_id: int, data: dict):
        schedule = self.get_schedule_for_user(user, schedule_id)
        update_fields = []

        if "name" in data:
            schedule.name = self._clean_name(data.get("name"))
            update_fields.append("name")
        if "prompt" in data:
            schedule.prompt = self._clean_prompt(data.get("prompt"))
            update_fields.append("prompt")
        if "model" in data:
            schedule.model = self._clean_model(data.get("model"))
            update_fields.append("model")

        recompute_next_run = False
        if "interval_minutes" in data:
            interval_minutes = self._clean_interval(data.get("interval_minutes"))
            if interval_minutes != schedule.interval_minutes:
                schedule.interval_minutes = interval_minutes
                recompute_next_run = True
            update_fields.append("interval_minutes")

        if "enabled" in data:
            enabled = bool(data.get("enabled"))
            if enabled and not schedule.enabled:
                recompute_next_run = True
            schedule.enabled = enabled
            update_fields.append("enabled")

        if recompute_next_run:
            schedule.next_run_at = timezone.now() + timedelta(
                minutes=schedule.interval_minutes
            )
            update_fields.append("next_run_at")

        if update_fields:
            update_fields.append("updated_on")
            schedule.save(update_fields=update_fields)
        return schedule

    def delete_schedule(self, user, schedule_id: int):
        self.get_schedule_for_user(user, schedule_id).delete()

    def _error_result(self, exc: Exception) -> str:
        if isinstance(exc, KumaError):
            message = str(exc).strip()
        else:
            logger.info("Kuma schedule execution failed: %s", exc)
            message = "The scheduled assistant run failed."
        if not message:
            message = "The scheduled assistant run failed."
        return message[: self.MAX_RESULT_LENGTH]

    def run_schedule(self, schedule: AssistantSchedule) -> AssistantSchedule:
        """
        Executes the schedule prompt once with Kuma, stores the answer in a new
        assistant chat, and updates the schedule execution fields. Errors are
        captured in the schedule instead of being raised so that periodic runs
        stay best effort.
        """

        now = timezone.now()
        service = KumaService()
        user = schedule.user
        workspace = schedule.workspace

        try:
            model = service.resolve_model(workspace, schedule.model)
            system_prompt = service.get_system_prompt(user, workspace)
            history = [{"role": "user", "content": schedule.prompt}]
            answer_parts: list[str] = []
            events = service.stream_answer(
                user,
                workspace,
                history,
                model,
                system_prompt,
            )
            for event in events:
                if event.get("type") == "token":
                    answer_parts.append(event.get("content") or "")
            answer = "".join(answer_parts).strip()
            if not answer:
                raise KumaProviderError("The assistant returned an empty response.")

            chat = service.create_chat(
                user, workspace, title=schedule.name[: self.MAX_NAME_LENGTH]
            )
            if chat.model != model:
                chat.model = model
                chat.save(update_fields=["model", "updated_on"])
            human_message = AssistantChatMessage.objects.create(
                chat=chat,
                role=AssistantChatMessage.Role.HUMAN,
                content=schedule.prompt,
            )
            service.finalize_answer(
                workspace,
                chat,
                model,
                human_message,
                answer,
            )
            status = "success"
            result = answer
        except Exception as exc:
            logger.info(
                "Kuma schedule %s failed: %s",
                schedule.id,
                exc.__class__.__name__,
            )
            status = "error"
            result = self._error_result(exc)

        schedule.last_run_at = now
        schedule.last_status = status
        schedule.last_result = result[: self.MAX_RESULT_LENGTH]
        schedule.next_run_at = now + timedelta(minutes=schedule.interval_minutes)
        schedule.save(
            update_fields=[
                "last_run_at",
                "last_status",
                "last_result",
                "next_run_at",
                "updated_on",
            ]
        )
        return schedule

    def run_due_schedules(self) -> list:
        now = timezone.now()
        due_schedules = (
            AssistantSchedule.objects.filter(
                enabled=True, next_run_at__lte=now
            )
            .select_related("user", "workspace")
            .order_by("id")
        )
        results = []
        for schedule in due_schedules:
            try:
                results.append(self.run_schedule(schedule))
            except Exception:
                logger.exception(
                    "Unexpected error while running assistant schedule %s.",
                    schedule.id,
                )
        return results
