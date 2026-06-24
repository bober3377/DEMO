"""Слой доступа к базе данных PostgreSQL для приложения «Мастер пол».

==================================================================
ЧТО МЕНЯТЬ ПОД ДРУГОЕ ЗАДАНИЕ (краткая карта файла):
- DB_CONFIG          -> впиши имя своей базы и пароль (см. ниже)
- calculate_discount -> пороги и проценты скидки (если другая шкала)
- get_partners       -> SQL: названия таблиц/столбцов
- get_partner        -> список полей партнёра (SELECT и keys)
- add/update_partner -> список столбцов при изменении полей
- get_partner_sales  -> SQL истории, если история про другое
Подробный разбор — в файле ШПАРГАЛКА.md
==================================================================
"""
import psycopg2


# Параметры подключения к БД. Поменяй под свою установку PostgreSQL.
# ВАЖНО: dbname и password — самое частое, что нужно поправить.
DB_CONFIG = {
    "host": "localhost",
    "port": 5432,
    "dbname": "master_pol",
    "user": "postgres",
    "password": "postgres",
}


def get_connection():
    """Возвращает новое подключение к базе данных."""
    return psycopg2.connect(**DB_CONFIG)


def calculate_discount(total_quantity):
    """Рассчитывает скидку партнёра по общему количеству проданной продукции.

    до 10000 - 0%, 10000-50000 - 5%, 50000-300000 - 10%, более 300000 - 15%.
    """
    if total_quantity < 10000:
        return 0
    if total_quantity < 50000:
        return 5
    if total_quantity < 300000:
        return 10
    return 15


def get_partners():
    """Возвращает список партнёров с рассчитанной скидкой.

    Для каждого партнёра считается суммарное проданное количество продукции,
    на его основе вычисляется индивидуальная скидка.
    """
    query = """
        SELECT p.partner_id,
               p.type,
               p.name,
               p.director,
               p.phone,
               p.rating,
               COALESCE(SUM(ps.quantity), 0) AS total_quantity
        FROM partner p
        LEFT JOIN partner_sale ps ON ps.partner_id = p.partner_id
        GROUP BY p.partner_id
        ORDER BY p.name;
    """
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(query)
            rows = cur.fetchall()

    partners = []
    for row in rows:
        partner_id, ptype, name, director, phone, rating, total = row
        partners.append({
            "id": partner_id,
            "type": ptype,
            "name": name,
            "director": director,
            "phone": phone,
            "rating": rating,
            "discount": calculate_discount(total),
        })
    return partners


def get_partner(partner_id):
    """Возвращает полные данные одного партнёра по идентификатору."""
    query = """
        SELECT partner_id, type, name, director, email, phone, address,
               inn, rating
        FROM partner
        WHERE partner_id = %s;
    """
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(query, (partner_id,))
            row = cur.fetchone()

    if row is None:
        return None
    keys = ["id", "type", "name", "director", "email", "phone", "address",
            "inn", "rating"]
    return dict(zip(keys, row))


def get_partner_types():
    """Возвращает уникальные типы партнёров для выпадающего списка."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT DISTINCT type FROM partner ORDER BY type;")
            return [r[0] for r in cur.fetchall()]


def add_partner(data):
    """Добавляет нового партнёра в базу данных."""
    query = """
        INSERT INTO partner (type, name, director, email, phone, address,
                             inn, rating)
        VALUES (%(type)s, %(name)s, %(director)s, %(email)s, %(phone)s,
                %(address)s, %(inn)s, %(rating)s);
    """
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(query, data)
        conn.commit()


def update_partner(partner_id, data):
    """Обновляет данные существующего партнёра."""
    query = """
        UPDATE partner
        SET type = %(type)s,
            name = %(name)s,
            director = %(director)s,
            email = %(email)s,
            phone = %(phone)s,
            address = %(address)s,
            inn = %(inn)s,
            rating = %(rating)s
        WHERE partner_id = %(id)s;
    """
    data = dict(data)
    data["id"] = partner_id
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(query, data)
        conn.commit()


def delete_partner(partner_id):
    """Удаляет партнёра из базы данных по идентификатору.

    Сначала удаляются связанные записи истории продаж (partner_sale),
    иначе внешний ключ не даст удалить партнёра.
    """
    with get_connection() as conn:
        with conn.cursor() as cur:
            # Сначала удаляем зависимые записи (история продаж).
            cur.execute("DELETE FROM partner_sale WHERE partner_id = %s;",
                        (partner_id,))
            # Затем самого партнёра.
            cur.execute("DELETE FROM partner WHERE partner_id = %s;",
                        (partner_id,))
        conn.commit()


def get_partner_sales(partner_id):
    """Возвращает историю реализации продукции партнёром.

    Наименование продукции, количество и дата продажи.
    """
    query = """
        SELECT pr.name, ps.quantity, ps.sale_date
        FROM partner_sale ps
        JOIN product pr ON pr.product_id = ps.product_id
        WHERE ps.partner_id = %s
        ORDER BY ps.sale_date DESC;
    """
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(query, (partner_id,))
            return cur.fetchall()
