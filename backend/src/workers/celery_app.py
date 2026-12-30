"""Celery: três filas isoladas (light, heavy, ai) e o beat (rotinas agendadas).

- light: EXIF, proxies, score de frames (Fase 3), várias por vez.
- heavy: empilhamento/tratamento (Fase 4), uma por vez, processo novo a cada tarefa, memória limitada no compose.
- ai: chamadas aos provedores de IA (espera de rede).
Tarefas devem ser idempotentes: `acks_late` + `reject_on_worker_lost` devolvem a tarefa à fila se o worker cair.
"""
import os

from celery import Celery
from celery.signals import worker_ready
from celery.schedules import crontab
from kombu import Queue

from ..core.config import settings

celery_app = Celery("smartcosmos", broker=settings.REDIS_URL, backend=settings.REDIS_URL, include=["src.workers.tasks", "src.workers.processing_tasks", "src.workers.visual_tasks"])

celery_app.conf.update(
    task_queues=(Queue("light"), Queue("heavy"), Queue("ai")),
    task_default_queue="light",
    task_routes={
        "src.workers.tasks.ping_light": {"queue": "light"},
        "src.workers.tasks.ping_heavy": {"queue": "heavy"},
        "src.workers.tasks.ping_ai": {"queue": "ai"},
        "src.workers.tasks.expire_quota_reservations": {"queue": "light"},
        "src.workers.tasks.generate_events": {"queue": "light"},
        "src.workers.tasks.load_geonames": {"queue": "light"},
        "src.workers.tasks.ensure_reference_data": {"queue": "light"},
        # Fases 3 e 4 (services/jobs.py manda cada uma na fila certa; o preview do tratamento vai na light)
        "src.workers.processing_tasks.analyze_frame": {"queue": "light"},
        "src.workers.processing_tasks.run_stack": {"queue": "heavy"},
        "src.workers.processing_tasks.run_copilot": {"queue": "ai"},
        "src.workers.visual_tasks.run_photo_review": {"queue": "ai"},
        "src.workers.visual_tasks.run_creative": {"queue": "ai"},
        "src.workers.processing_tasks.run_analysis": {"queue": "light"},
        "src.workers.processing_tasks.clean_tmp": {"queue": "light"},
        "src.workers.processing_tasks.apply_raw_retention": {"queue": "light"},
        "src.workers.processing_tasks.send_event_alerts": {"queue": "light"},
    },
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    task_track_started=True,
    result_expires=3600,
    timezone="America/Sao_Paulo",
    broker_connection_retry_on_startup=True,
    beat_schedule={
        "expirar-reservas-de-cota": {"task": "src.workers.tasks.expire_quota_reservations", "schedule": crontab(minute=5)},
        "limpar-rascunhos": {"task": "src.workers.processing_tasks.clean_tmp", "schedule": crontab(minute=35)},
        "lembretes-de-eventos": {"task": "src.workers.processing_tasks.send_event_alerts", "schedule": crontab(minute="*/15")},
        "retencao-dos-originais": {"task": "src.workers.processing_tasks.apply_raw_retention", "schedule": crontab(minute=50, hour=4)},
        "dados-de-referencia": {"task": "src.workers.tasks.ensure_reference_data", "schedule": crontab(minute=20, hour=3, day_of_month=1)},
    },
)



@worker_ready.connect
def _on_worker_ready(sender=None, **_):
    """O worker da fila leve confere os dados de referência (eventos, cidades) assim que sobe."""
    if os.environ.get("WORKER_NAME") == "light":
        sender.app.send_task("src.workers.tasks.ensure_reference_data", queue="light")


# O comando do compose é `celery -A src.workers.celery_app ...`: o Celery procura `app`/`celery` no módulo.
app = celery_app
