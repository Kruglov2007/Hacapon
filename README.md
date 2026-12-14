# Hacapon

**Hacapon** — веб-платформа для поиска хакатонов, регистрации участников и формирования команд.

## Возможности

- Каталог хакатонов с поиском по названию и описанию, фильтрами по статусу, дате и треку.
- Просмотр карточек каталога в карусели.
- Регистрация и вход, профиль участника, редактирование навыков и смена пароля.
- Восстановление доступа по email. Если SMTP не настроен, письма выводятся в консоль приложения.
- Создание хакатона пользователем с ролью организатора: название, описание, даты и основной трек.
- Регистрация на хакатон с выбором трека и описанием своей роли.
- Создание команды, вступление по коду и отправка заявки капитану команды.
- Раздел вопросов организаторам.
- Управление данными через Django Admin (`/admin/`).

## Технологии

- Python 3.13
- Django 6.1.4
- SQLite
- Bootstrap 5 и HTMX
- Docker и Docker Compose

Версии Python-пакетов закреплены в `requirements.txt`.

## Запуск локально

Нужен Python 3.13 и `pip`.

В PowerShell из корневой папки проекта:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install -r requirements.txt
cd .\hackathon_platform
py manage.py migrate
py manage.py createsuperuser
py manage.py runserver
```

Сайт будет доступен по адресу <http://127.0.0.1:8000/>, панель управления — <http://127.0.0.1:8000/admin/>.

Для Linux или macOS команды создания окружения и запуска отличаются:

```bash
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cd hackathon_platform
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

## Настройки окружения

Настройки можно передать переменными окружения или записать в файл `hackathon_platform/.env`. Для локальной разработки доступны:

```dotenv
DJANGO_DEBUG=1
DJANGO_SECRET_KEY=replace-with-a-private-key
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1
```

Для отправки писем по SMTP также задайте `EMAIL_HOST_USER` и `EMAIL_HOST_PASSWORD`; при необходимости можно указать `EMAIL_HOST` и `EMAIL_PORT`. Не добавляйте реальные ключи и пароли в Git.

## Запуск через Docker Compose

Из корневой папки проекта выполните:

```bash
docker compose run --rm web python manage.py migrate
docker compose up --build
```

После запуска приложение доступно по адресу <http://localhost:8000/>. Для создания администратора:

```bash
docker compose exec web python manage.py createsuperuser
```

При публикации проекта задайте собственный `DJANGO_SECRET_KEY`, а также подходящие значения `DJANGO_DEBUG` и `DJANGO_ALLOWED_HOSTS`. Compose-конфигурация использует локальный ключ только как значение по умолчанию для разработки.

## Тесты и проверки

Из папки `hackathon_platform`:

```bash
py manage.py test hackathons
py manage.py check
```

На Linux и macOS замените `py` на `python`.

## Структура проекта

```text
Hacapon/
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── hackathon_platform/
    ├── manage.py
    ├── hackathon_platform/   # настройки и URL-конфигурация Django
    └── hackathons/           # модели, представления, шаблоны и тесты
```

## Соответствие требованиям и текущие ограничения

| Требование | Реализация |
|---|---|
| Аутентификация и восстановление пароля | Регистрация, вход, смена пароля и сброс доступа |
| CRUD основного ресурса | Управление моделями через Django Admin; профиль можно редактировать |
| Валидация | Проверки Django-форм и серверных представлений |
| Поиск | Поиск и фильтры каталога хакатонов |
| CSS-фреймворк | Bootstrap |
| Реляционная база данных | SQLite |
| Закреплённые зависимости | `requirements.txt` |
| Docker и Compose | `Dockerfile` и `docker-compose.yml` |
| Тесты | Django tests в приложении `hackathons` |
| Пагинация каталога | Карусель переключает карточки с хакатонами|
| GitHub и история коммитов | Присутствует|

