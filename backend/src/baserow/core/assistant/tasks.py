from baserow.config.celery import app

ASSISTANT_SCHEDULES_INTERVAL_SECONDS = 60.0
RUN_DUE_ASSISTANT_SCHEDULES_TASK_NAME = (
    "baserow.core.assistant.tasks.run_due_assistant_schedules"
)


@app.task
def run_due_assistant_schedules():
    from baserow.core.assistant.schedules import KumaScheduleService

    return len(KumaScheduleService().run_due_schedules())


@app.on_after_finalize.connect
def setup_periodic_assistant_schedule_tasks(sender, **kwargs):
    sender.add_periodic_task(
        ASSISTANT_SCHEDULES_INTERVAL_SECONDS,
        run_due_assistant_schedules.s(),
        name=RUN_DUE_ASSISTANT_SCHEDULES_TASK_NAME,
    )
