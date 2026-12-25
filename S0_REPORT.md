# AeroDock — Отчёт по стадии S0 (Project Bootstrap)

**Дата:** 2026-11-28
**Ветка:** `feature/aerodock-panel-bootstrap` (создана от `main` @ `592f1503`)
**Коммиты стадии:**

| SHA | Содержание |
| --- | --- |
| `7faa461` | Пакет `panel/org.aerodock.panel` (metadata.json + contents/ui/main.qml) |
| `fe5afbf` | Секция S0 в `tests/validate.py` (85 → 110 проверок) |
| см. git log | Настоящий отчёт `S0_REPORT.md` |

Статус: **структурные проверки пройдены полностью (110/110 PASS)**;
установка в Plasma-runtime и создание панели не выполнялись (в среде
разработки отсутствует KDE/KPackage — зафиксировано как NOT TESTED,
перенесено на целевую систему Manjaro, см. § 5 и § 6).

---

## 1. Инвентаризация P1 (7.1)

Существующая реализация P1/P1.1 (ветка `main`, коммит `592f1503`)
изучена полностью: все файлы прочитаны, содержимое зафиксировано.
**P1 не изменялся ни одним способом** (git-хэши деревьев `package/`,
`docs/`, `stages/` в ветке побитово совпадают с `main`).

### 1.1. Найденные компоненты и потенциал переиспользования

| Файл P1 | Назначение | Переиспользование в новой архитектуре |
| --- | --- | --- |
| `package/metadata.json` | Метаданные апплета `com.aerodock.plasma` (Plasma/Applet) | Не копируется (новый пакет имеет свой ID и тип containment), но служит образцом структуры |
| `package/contents/ui/main.qml` | `PlasmoidItem`-хост: `TasksModel`, синхронизация пиннинга, Layout | Паттерн хоста переносится в S1+: та же модель и пиннинг будут жить в хосте нового containment |
| `package/contents/ui/DockView.qml` | Визуальный док — переиспользуемый компонент без `Plasmoid.*` (TD-010) | **Высокий потенциал:** спроектирован именно под хостинг containment'ом; входы — properties + tasksModel, выход — сигнал `configureRequested()` |
| `DockBackground.qml`, `DockIcon.qml`, `DockContextMenu.qml` | Параметризованные листья вью | Переиспользуются как есть (не зависят от апплета) |
| `config.qml`, `ConfigGeneral.qml` | Конфиг-диалог (KConfig XT, `cfg_*`) | Переиспользуется паттерн; источник конфигурации у containment — тот же механизм |
| `package/contents/config/main.xml` | Полная KConfig XT-схема | Переиспользуется по мере стадий |
| `tests/validate.py` | Структурная валидация (85 проверок) | Расширена секцией S0 (+25), предыдущие проверки не изменены |
| `docs/01-research.md` | Верифицированный API-реестр (источники upstream) | Справочник для S1+ |
| `docs/02-architecture.md` | ADR-001…007 | Применяются; ADR-005 («док живёт в панели как апплет») замещается новой архитектурой собственного containment |
| `docs/technical-decisions.md` | TD-001…TD-010 | Остаются в силе (особенно TD-010 — граница DockView) |
| `CMakeLists.txt`, `.github/workflows/validate.yml` | Сборка P1 + CI (`python3 tests/validate.py` on push) | CI автоматически покрывает новые S0-проверки |

### 1.2. Важное уточнение по TaskDataProvider

**Отдельный класс `TaskDataProvider` в P1 отсутствует.** Данные задач
получаются прямой инстанциацией `org.kde.taskmanager` `TasksModel` в
хосте `main.qml` (решения TD-001/ADR-002; проверено и по коду, и по
документации). Ответ на вопрос «сохранять ли TaskDataProvider P1 или
заменить прямым доступом к `org.kde.taskmanager`» тем самым разрешается:
P1 уже использует прямой доступ через `TasksModel` — второй системы
данных нет и не создавалось. Для S-стадий рекомендовано сохранить этот
же подход (единая модель как источник истины).

### 1.3. Что не анализировалось

Runtime-поведение P1 (приёмочные тесты P1/P1.1 на целевой машине сами по
себе находятся в состоянии pending — см. `stages/P1-basic-dock.md`,
`stages/P1.1-dock-view.md`); эти тесты не входят в объём S0.

---

## 2. Реализованная структура (7.2)

Добавленное в ветке `feature/aerodock-panel-bootstrap`:

```
AeroDock/
├── panel/                          # НОВОЕ: субпроект Panel containment
│   └── org.aerodock.panel/         # имя каталога == KPlugin.Id
│       ├── metadata.json           # KPlugin.Id org.aerodock.panel,
│       │                           # X-Plasma-ContainmentType "Panel"
│       └── contents/
│           └── ui/
│               └── main.qml        # ContainmentItem { id: root } — минимум S0
├── tests/
│   └── validate.py                 # ИЗМЕНЕНО: + секция S0 (110 проверок)
└── S0_REPORT.md                    # НОВОЕ: этот отчёт
```

`package/` (P1-апплет `com.aerodock.plasma`) — **не тронут**.

`main.qml` нового пакета (полное содержимое):

```qml
/*
    SPDX-FileCopyrightText: 2026 AeroDock contributors
    SPDX-License-Identifier: GPL-3.0-or-later

    AeroDock — Panel containment skeleton (stage S0).

    Intentionally minimal: stage S0 proves the package structure and
    the metadata only. The dock UI, task data, layout and configuration
    are introduced by later stages.
*/

import QtQuick

import org.kde.plasma.plasmoid

ContainmentItem {
    id: root
}
```

Ключевые поля `metadata.json`:

```json
{
    "KPackageStructure": "Plasma/Applet",
    "KPlugin": {
        "Category": "Containments",
        "Description": "Independent floating Dock for KDE Plasma 6",
        "Id": "org.aerodock.panel",
        "License": "GPL-3.0-or-later",
        "Name": "AeroDock",
        "Version": "0.1.0",
        "Icon": "preferences-desktop",
        "Authors": [ … ],
        "Website": "https://github.com/Platonayzer/AeroDock"
    },
    "X-Plasma-API-Minimum-Version": "6.0",
    "X-Plasma-ContainmentType": "Panel"
}
```

---

## 3. Архитектурные решения (7.3)

1. **Регистрация плагина** — только через метаданные KPackage
   (`KPackageStructure: "Plasma/Applet"` + `X-Plasma-ContainmentType:
   "Panel"`), установка `kpackagetool6 -t Plasma/Applet -i …`. Никаких
   правок системных файлов Plasma и C++-плагинов не требуется.
2. **Тип именно `"Panel"`** — штатные механизмы создания панелей Plasma
   фильтруют плагины по значению `X-Plasma-ContainmentType == "Panel"`;
   литерал `"CustomPanel"` этими механизмами не выбирается и потому не
   используется. Сверено с upstream-примерами (см. п. 5 ниже).
3. **Корень `ContainmentItem`** — верифицированный корневой элемент
   containment-пакета Plasma 6 (модуль `org.kde.plasma.plasmoid`,
   импорт без номера версии). `PlasmoidItem` не используется:
   это корень апплета; отдельное окно тоже не создаётся — rendering
   и размещение панели выполняет штатный `PanelView` из
   plasma-workspace/plasma-desktop.
4. **Без C++ в S0** — минимальный пакет чисто QML; инфраструктура
   панели (PanelView, struts, hidden-режимы) предоставляется самим
   Plasma. Продолжает действовать принцип ADR-004 «C++ — эскалация,
   не основа».
5. **Отделение от P1** — новый пакет живёт в собственном каталоге
   `panel/org.aerodock.panel` (имя каталога = ID плагина), ID
   (`org.aerodock.panel` ≠ `com.aerodock.plasma`) и структура P1 не
   изменены. Сосуществование обоих пакетов закреплено проверками S0-04.
6. **`NoDisplay` намеренно отсутствует** — в отличие от upstream
   `org.kde.panel` (у него `NoDisplay: true`, панель создаётся
   программно), наш containment должен появляться в штатном меню
   добавления панелей Plasma.
7. **Лицензия** — `GPL-3.0-or-later` для нового пакета (по образцу из
   спецификации S0); P1 остаётся `GPL-2.0-or-later`. Замечание:
   код «GPL-2.0-or-later» допускает включение в работы
   «GPL-3.0-or-later», так что будущее переиспользование QML P1 не
   блокируется; целевую лицензию итогового проекта стоит подтвердить.
8. **`Category: "Containments"`** — по конвенции upstream-панелей
   (plasma-mobile Phone Panel); `X-Plasma-API-Minimum-Version: "6.0"`
   обязателен для Plasma 6.
9. **Сверка метаданных с актуальными примерами Plasma 6** (upstream,
   зеркала github.com/KDE):
   - `plasma-workspace/containments/panel/metadata.json` не существует;
     настоящий containment панели — `plasma-desktop/containments/panel`
     (`X-Plasma-ContainmentType: "Panel"`, `NoDisplay: true`,
     `X-Plasma-API-Minimum-Version: "6.0"`);
   - `plasma-mobile/containments/panel/metadata.json` — реальный QML
     Panel-containment **без** `NoDisplay`, `Category: "Containments"`
     (ближайший образец для нас);
   - `plasma-workspace/shell/autotests/data/testpanel/` — минимальный
     эталон QML Panel-containment: корень `ContainmentItem`, импорт
     `org.kde.plasma.plasmoid` без версии.

---

## 4. Проверки (7.4)

Среда разработки: Debian 13 (sandbox), Python 3.12.16, `jq`;
`kpackagetool6`, QML-runtime, cmake — **отсутствуют** в среде
(проверено `command -v`), поэтому runtime-проверки выполнены быть не
могли и честно помечены NOT TESTED.

| # | Проверка | Инструмент | Результат |
| --- | --- | --- | --- |
| 1 | JSON-валидность `metadata.json` | `python3 json`, `jq -e .` | **PASS** |
| 2 | Обязательные файлы пакета (S0-01) | `tests/validate.py` | **PASS** |
| 3 | Правила метаданных: ID, KPackageStructure, `X-Plasma-ContainmentType == "Panel"`, MinVersion ≥ 6.0, обязательные поля, отсутствие `NoDisplay` и legacy-ключей (S0-02, 12 проверок) | `tests/validate.py` | **PASS** |
| 4 | QML: корень `ContainmentItem`, отсутствие `PlasmoidItem`, импорт `org.kde.plasma.plasmoid` без версии, баланс скобок, отсутствие TaskManager и таймеров (S0-03, 8 проверок) | `tests/validate.py` | **PASS** |
| 5 | Сосуществование P1 и panel: ID не пересекаются, P1-пакет присутствует без изменений (S0-04, 3 проверки) | `tests/validate.py` + git tree-hash | **PASS** |
| 6 | Полный структурный набор: P0 (34) + P1 (26) + P1.1 (25) + S0 (25) = **110/110** | `python3 tests/validate.py`, два прогона (до push на полном зеркале и после push на восстановленном дереве ветки) | **PASS** (`OK: all 110 checks passed`, exit 0) |
| 7 | Синтаксис команд `kpackagetool6` | man-страница (man.archlinux.org/man/kpackagetool6.1) | **PASS** — подтверждены `-t/--type`, `-i/--install`, `-u/--upgrade`, `-l/--list`, `-r/--remove`; опции `--validate` **не существует** (в командах не используется) |
| 8 | CI (`validate.yml` on push) | GitHub Actions | Запущен автоматически на оба коммита; статус смотреть в закладке Actions репозитория — **NOT TESTED из текущей среды** (инструментарий не отображает результаты Actions) |
| 9 | Установка пакета `kpackagetool6 -t Plasma/Applet -i` | требует Plasma/KPackage runtime | **NOT TESTED** (нет KDE в среде разработки; перенесено на Manjaro, см. § 5) |
| 10 | Загрузка QML в runtime / создание панели / PanelView | требует Plasma сессии | **NOT TESTED** (перенесено на Manjaro, см. § 6) |

Ни одна проверка не провалена (FAIL — 0).

---

## 5. Инструкция по установке на целевой системе (7.5)

Manjaro KDE Plasma 6 (Wayland), установка пользовательского уровня.

```bash
# из корня репозитория (ветка feature/aerodock-panel-bootstrap)
cd panel

# установить (пользовательский уровень, без sudo)
kpackagetool6 -t Plasma/Applet -i org.aerodock.panel

# убедиться, что пакет появился в списке установленных
kpackagetool6 -t Plasma/Applet -l | grep aerodock

# после изменения файлов пакета — обновление
kpackagetool6 -t Plasma/Applet -u org.aerodock.panel

# откаты / удаление (при необходимости)
kpackagetool6 -t Plasma/Applet -r org.aerodock.panel
```

Примечания:

- `-l` — список установленных пакетов; `-u` — обновление указанного
  пакета (это разные операции; не путать их между собой).
- Точный набор опций установленной версии перед использованием можно
  перепроверить: `kpackagetool6 --help`.
- CMake для S0 не требуется и не менялся (сборка P1 осталась без
  изменений; вопрос отдельной цели установки для `panel/` решается в
  последующих стадиях, когда появится что устанавливать сверх
  минимального пакета).
- Если Plasma не подхватит пакет сразу — перезапустить
  `plasmashell --replace & disown` или перелогиниться.

---

## 6. Подготовка к стадии S1 (7.6)

Что необходимо проверить пользователю на реальной системе
(Manjaro KDE Plasma 6, Wayland), прежде чем S1 начнётся:

1. Установить пакет командами из § 5.
2. `kpackagetool6 -t Plasma/Applet -l` показывает `org.aerodock.panel`.
3. Перезапустить plasmashell (или перелогиниться).
4. ПКМ по рабочему столу → **Добавить панель** (в Plasma 6: режим
   редактирования → Add Panel / «Добавить панель»): в списке типов
   панелей должен появиться **AeroDock**.
5. Создать панель AeroDock: у края экрана появляется пустая тонкая
   панель — это и есть штатный `PanelView`, хостящий наш containment.
   Панель можно перетаскивать, менять высоту стандартными средствами.
6. `journalctl --user -f | grep -i plasmashell` — при создании панели
   не должно быть QML-ошибок, относящихся к org.aerodock.panel.
7. Зафиксировать точную версию Plasma (`plasmashell --version`) —
   заявленное окно поддержки 6.0–6.3.
8. Сообщить результаты (включая любые ошибки) — они будут внесены в
   документацию стадии, после чего S1 (минимальная визуальная
   структура внутри панели) начнётся только после подтверждения.

---

## 7. Замечания и риски

1. **`AERODOCK_TECHNICAL_SPEC.md` не найден в репозитории** (ветка
   `main` — единственная, файла нет ни в корне, ни в `docs/`). S0
   выполнен по тексту задания стадии (который содержит все
   архитектурные требования) и по документам репозитория
   (`docs/`, `stages/`). Рекомендуется добавить файл спецификации в
   репозиторий и сверить с ним отчёт.
2. Приёмочные on-target тесты P1/P1.1 остаются pending (унаследованный
   статус, вне объёма S0); они не блокируют S0, но должны быть закрыты
   до полной приёмки новых стадий.
3. Первый коммит стадии (`7faa461`) в тексте сообщения упоминал
   S0-проверки, фактически добавленные следующим коммитом (`fe5afbf`);
   итоговое состояние ветки корректно и согласовано.
