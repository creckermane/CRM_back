from fastapi import FastAPI, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload
from typing import List, Optional

# Изменено: абсолютные импорты
import models
import schemas
import services
import database  # Импортируем database целиком

# Создаем все таблицы в базе данных, если они еще не существуют.
database.Base.metadata.create_all(bind=database.engine)

app = FastAPI(
    title="Mini-CRM Lead Distribution API",
    description="API для распределения лидов между операторами по источникам.",
    version="1.0.0",
)

@app.get("/")
async def read_root():
    return {"message": "Welcome to Mini-CRM Lead Distribution API! Go to /docs for API documentation."}



# Эндпоинты для управления операторами
@app.post("/operators/", response_model=schemas.Operator, status_code=status.HTTP_201_CREATED,
          summary="Создать нового оператора")
def create_operator(operator: schemas.OperatorCreate, db: Session = Depends(database.get_db)):
    """
    Создает нового оператора с указанным именем, лимитом активных лидов и статусом активности.
    """
    db_operator = models.Operator(**operator.dict())
    db.add(db_operator)
    db.commit()
    db.refresh(db_operator)
    return db_operator


@app.get("/operators/", response_model=List[schemas.Operator], summary="Получить список всех операторов")
def read_operators(skip: int = 0, limit: int = 100, db: Session = Depends(database.get_db)):
    """
    Возвращает список всех зарегистрированных операторов.
    """
    operators = db.query(models.Operator).offset(skip).limit(limit).all()
    return operators


@app.get("/operators/{operator_id}", response_model=schemas.Operator, summary="Получить информацию об операторе по ID")
def get_operator(operator_id: int, db: Session = Depends(database.get_db)):
    """
    Возвращает информацию об операторе по его уникальному идентификатору.
    """
    db_operator = services.get_operator_by_id(db, operator_id)
    if db_operator is None:
        raise HTTPException(status_code=404, detail="Operator not found")
    return db_operator


@app.patch("/operators/{operator_id}", response_model=schemas.Operator, summary="Обновить данные оператора")
def update_operator(operator_id: int, operator_update: schemas.OperatorUpdate, db: Session = Depends(database.get_db)):
    """
    Обновляет имя, лимит активных лидов или статус активности оператора.
    """
    db_operator = services.get_operator_by_id(db, operator_id)
    if db_operator is None:
        raise HTTPException(status_code=404, detail="Operator not found")

    update_data = operator_update.dict(exclude_unset=True)  # Исключаем поля, которые не были переданы
    for key, value in update_data.items():
        setattr(db_operator, key, value)  # Обновляем атрибуты объекта

    db.add(db_operator)
    db.commit()
    db.refresh(db_operator)
    return db_operator


# Эндпоинты для управления источниками
@app.post("/sources/", response_model=schemas.Source, status_code=status.HTTP_201_CREATED,
          summary="Создать новый источник (бот)")
def create_source(source: schemas.SourceCreate, db: Session = Depends(database.get_db)):
    """
    Создает новый источник обращений (например, Telegram-бот, VK-бот).
    """
    db_source = models.Source(**source.dict())
    db.add(db_source)
    db.commit()
    db.refresh(db_source)
    return db_source


@app.get("/sources/", response_model=List[schemas.Source], summary="Получить список всех источников")
def read_sources(skip: int = 0, limit: int = 100, db: Session = Depends(database.get_db)):
    """
    Возвращает список всех зарегистрированных источников обращений.
    """
    sources = db.query(models.Source).offset(skip).limit(limit).all()
    return sources


@app.get("/sources/{source_id}", response_model=schemas.Source, summary="Получить информацию об источнике по ID")
def get_source(source_id: int, db: Session = Depends(database.get_db)):
    """
    Возвращает информацию об источнике по его уникальному идентификатору.
    """
    db_source = services.get_source_by_id(db, source_id)
    if db_source is None:
        raise HTTPException(status_code=404, detail="Source not found")
    return db_source


# Эндпоинты для настройки распределения
@app.put("/sources/{source_id}/config/", response_model=List[schemas.SourceOperatorConfig],
         summary="Настроить или обновить распределение операторов для источника")
def configure_source_operators(source_id: int, configs: List[schemas.SourceOperatorConfigCreate],
                               db: Session = Depends(database.get_db)):
    """
    Настраивает или полностью обновляет список операторов и их веса для заданного источника.
    Существующие конфигурации для этого источника будут удалены и заменены новыми.
    """
    source = services.get_source_by_id(db, source_id)
    if not source:
        raise HTTPException(status_code=404, detail="Source not found")

    # Удаляем все старые конфигурации для этого источника
    db.query(models.SourceOperatorConfig).filter(models.SourceOperatorConfig.source_id == source_id).delete()
    db.commit()  # Фиксируем удаление

    created_configs = []
    for config_data in configs:
        operator = services.get_operator_by_id(db, config_data.operator_id)
        if not operator:
            raise HTTPException(status_code=404, detail=f"Operator with ID {config_data.operator_id} not found")

        db_config = models.SourceOperatorConfig(source_id=source_id, **config_data.dict())
        db.add(db_config)
        created_configs.append(db_config)

    db.commit()  # Фиксируем создание новых конфигураций
    for cfg in created_configs:
        db.refresh(cfg)  # Обновляем объекты, чтобы получить их ID
    return created_configs


# Эндпоинт для регистрации нового обращения
@app.post("/calls/", response_model=schemas.Call, status_code=status.HTTP_201_CREATED,
          summary="Зарегистрировать новое обращение и распределить его")
def register_call(call_data: schemas.CallCreate, db: Session = Depends(database.get_db)):
    """
    Регистрирует новое обращение от лида из определенного источника.
    Система автоматически находит или создает лида, определяет источник,
    выбирает подходящего оператора по правилам распределения (веса, лимиты, активность)
    и сохраняет обращение.
    """
    # 1. Найти или создать лида
    lead = services.get_or_create_lead(db, call_data.external_lead_id)

    # 2. Найти источник
    source = services.get_source_by_name(db, call_data.source_name)
    if not source:
        raise HTTPException(status_code=404,
                            detail=f"Source '{call_data.source_name}' not found. Please create it first.")

    # 3. Выбрать оператора по правилам
    chosen_operator = services.choose_operator(db, source.id)

    # 4. Создать обращение
    new_call = services.create_new_call(
        db, lead, source, chosen_operator, call_data.additional_data
    )

    # В README указано: "Если подходящих операторов нет: можно создать обращение без оператора".
    # Мы выбрали этот вариант, поэтому 4xx ошибку не возвращаем, даже если оператор не назначен.
    return new_call


# Эндпоинты для просмотра состояния и отчетов
@app.get("/leads/{lead_id}/calls/", response_model=schemas.Lead, summary="Получить все обращения для конкретного лида")
def get_lead_calls(lead_id: int, db: Session = Depends(database.get_db)):
    """
    Возвращает информацию о лиде и список всех его обращений.
    """
    # Используем joinedload для жадной загрузки связанных обращений,
    # чтобы избежать N+1 проблемы при сериализации.
    lead = db.query(models.Lead).options(joinedload(models.Lead.calls)).filter(models.Lead.id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")

    return lead


@app.get("/reports/distribution/", response_model=schemas.DistributionReport,
         summary="Получить отчет по распределению и нагрузке")
def get_distribution_report(db: Session = Depends(database.get_db)):
    """
    Возвращает сводный отчет, включающий текущую нагрузку операторов
    и количество обращений по каждому источнику.
    """
    operators_load = services.get_operators_load_report(db)
    calls_by_source = services.get_calls_by_source_report(db)

    return schemas.DistributionReport(
        operators_load=operators_load,
        calls_by_source=calls_by_source
    )