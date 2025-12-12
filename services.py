import random
from typing import Optional, List, Tuple

from sqlalchemy.orm import Session
from sqlalchemy import func

# Изменено: абсолютные импорты
import models
import schemas


# Функции для работы с Lead
def get_or_create_lead(db: Session, external_lead_id: str) -> models.Lead:
    """
    Находит существующего лида по external_id или создает нового.
    """
    lead = db.query(models.Lead).filter(models.Lead.external_id == external_lead_id).first()
    if not lead:
        lead = models.Lead(external_id=external_lead_id)
        db.add(lead)
        db.commit()
        db.refresh(lead)
    return lead


# Функции для работы с Source
def get_source_by_name(db: Session, source_name: str) -> Optional[models.Source]:
    """
    Находит источник по его имени.
    """
    return db.query(models.Source).filter(models.Source.name == source_name).first()


def get_source_by_id(db: Session, source_id: int) -> Optional[models.Source]:
    """
    Находит источник по его ID.
    """
    return db.query(models.Source).filter(models.Source.id == source_id).first()


# Функции для работы с Operator
def get_operator_by_id(db: Session, operator_id: int) -> Optional[models.Operator]:
    """
    Находит оператора по его ID.
    """
    return db.query(models.Operator).filter(models.Operator.id == operator_id).first()


# Логика распределения
def choose_operator(db: Session, source_id: int) -> Optional[models.Operator]:
    """
    Выбирает оператора для нового обращения на основе весов и лимитов.
    """
    # 1. Получаем все конфигурации операторов для данного источника,
    #    которые активны и не превышают свой лимит.
    #    Используем join, чтобы сразу отфильтровать по свойствам оператора.
    available_configs = (
        db.query(models.SourceOperatorConfig)
        .join(models.Operator)
        .filter(
            models.SourceOperatorConfig.source_id == source_id,
            models.Operator.is_active == True,
            models.Operator.current_leads_count < models.Operator.max_leads
        )
        .all()
    )

    if not available_configs:
        # Если нет подходящих операторов, возвращаем None
        return None

    # 2. Извлекаем операторов и их веса из доступных конфигураций
    operators_with_weights: List[Tuple[models.Operator, int]] = []
    for config in available_configs:
        # Важно: config.operator уже загружен благодаря join
        operators_with_weights.append((config.operator, config.weight))

    # 3. Вычисляем общую сумму весов
    total_weight = sum(weight for _, weight in operators_with_weights)

    if total_weight == 0:
        # Если все веса равны 0 (или нет операторов), то выбрать некого
        return None

    # 4. Выбираем оператора случайным образом с учетом весов
    # random.choices возвращает список, поэтому берем первый элемент [0]
    chosen_operator: models.Operator = random.choices(
        [op for op, _ in operators_with_weights],  # Список операторов
        weights=[weight for _, weight in operators_with_weights],  # Список весов
        k=1  # Выбрать 1 элемент
    )[0]

    # 5. Повторная проверка лимита выбранного оператора (на случай конкурентной гонки).
    # Это упрощенная проверка. В реальной системе нужна транзакция и блокировка.
    db.refresh(chosen_operator)  # Обновляем данные оператора из БД
    if chosen_operator.current_leads_count >= chosen_operator.max_leads:
        # Если выбранный оператор уже превысил лимит, то он больше не подходит.
        # Для простоты, в рамках этого тестового задания, мы просто возвращаем None.
        return None

    return chosen_operator


# Функции для работы с Call
def create_new_call(
        db: Session,
        lead: models.Lead,
        source: models.Source,
        operator: Optional[models.Operator],
        additional_data: Optional[str] = None
) -> models.Call:
    """
    Создает новое обращение и, если оператор назначен, увеличивает его нагрузку.
    """
    call = models.Call(
        lead_id=lead.id,
        source_id=source.id,
        operator_id=operator.id if operator else None,
        is_active=True,  # Новое обращение всегда активно
        additional_data=additional_data
    )
    db.add(call)

    if operator:
        # Увеличиваем счетчик активных лидов у оператора
        operator.current_leads_count += 1
        db.add(operator)  # Сохраняем изменения в операторе

    db.commit()  # Фиксируем все изменения в БД
    db.refresh(call)  # Обновляем объект call, чтобы получить его ID и другие сгенерированные поля
    if operator:
        db.refresh(operator)  # Обновляем объект operator, чтобы current_leads_count был актуален

    return call


# Функции для отчетов
def get_operators_load_report(db: Session) -> List[schemas.OperatorLoadReport]:
    """
    Возвращает отчет по текущей нагрузке операторов.
    """
    operators_data = (
        db.query(models.Operator.name, models.Operator.current_leads_count, models.Operator.max_leads)
        .all()
    )
    return [schemas.OperatorLoadReport(name=op.name, current_leads=op.current_leads_count, max_leads=op.max_leads)
            for op in operators_data]


def get_calls_by_source_report(db: Session) -> List[schemas.CallsBySourceReport]:
    """
    Возвращает отчет по количеству обращений по каждому источнику.
    """
    calls_data = (
        db.query(models.Source.name, func.count(models.Call.id))
        .outerjoin(models.Call)  # Используем outerjoin, чтобы включить источники без обращений
        .group_by(models.Source.name)
        .all()
    )
    return [schemas.CallsBySourceReport(source_name=s_name, total_calls=count)
            for s_name, count in calls_data]