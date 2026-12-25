# AeroDock — Отчёт по стадии S1 (Runtime Validation)

**Дата:** 2026-11-28
**Ветка:** `test/aerodock-s1-runtime-validation` (создана от `main` @ `cf3a4ea`, merge PR #1 стадии S0)
**Коммиты стадии:**

| SHA | Содержание |
| --- | --- |
| см. git log | `tests/s1/` — runtime-validation kit (9 сценариев + 3 JS + README) + `.gitignore` |
| см. git log | Секция S1 в `tests/validate.py` (110 → 178 проверок), настоящий отчёт `S1_REPORT.md`, запись в `CHANGELOG.md` |

**Контракт стадии:** пакет `org.aerodock.panel` обязан существовать на целевой
системе как самостоятельная панель Plasma (containment типа `Panel`, корень
`ContainmentItem`, собственный нативный `PanelView`, persistия, безопасное
удаление). Стадия S1 — **валидация, не разработка**: функционал доки
(иконки, TaskManager, AutoHide/Dodge, настройки) не добавлялся и добавляться
не должен (это S2+).

**Статус кратко:** все статические проверки пройдены (178/178 PASS); runtime-
проверки на целевой Manjaro-машине **не выполнялись из среды разработки**
(в ней нет Plasma — см. § 1.1) — подготовлен полный валидационный kit
(`tests/s1/`), выполнение вынесено на пользователя (§ 6). Частичное
пользовательское подтверждение уже есть: «пакет установлен, панель
AeroDock появляется» — что именно оно покрывает, см. § 2.

---

## 1. Окружение (13.1 Environment)

### 1.1. Среда разработки (где выполнялись статические проверки)

Debian GNU/Linux 13 (trixie), ядро 5.10.134; Python 3.12.16; `jq`, `dbus-send`,
`journalctl`, `systemctl`, `git` доступны.

**Plasma-окружения нет** (проверено `command -v` для каждого инструмента):

```
plasmashell: command not found
kpackagetool6: command not found
kwin_wayland: command not found
qmake6: command not found
plasma-interactiveconsole: command not found
XDG_SESSION_TYPE=<пусто> (headless-среда)
```

Следствие: **никакие runtime-проверки Plasma (установка пакета, создание
панели, PanelView, рестарт, логи) в среде разработки выполнены быть не
могли** — они честно помечены NOT TESTED / USER CONFIRMATION и вынесены на
целевую систему (§ 6). Все заявленные ниже PASS — статические проверки,
действительно выполненные в этой среде.

### 1.2. Целевая среда (Manjaro, KDE Plasma 6, Wayland)

Целевая машина недоступна из среды разработки напрямую. Что о ней известно:

| Факт | Источник | Статус |
| --- | --- | --- |
| Пакет `org.aerodock.panel` установлен; панель AeroDock появляется на экране | сообщение пользователя (успех S0) | подтверждено пользователем (без логов/скриншотов) |
| Plasma 6, сессия Wayland | постановка задачи стадии | заявлено, не измерено |
| plasma-workspace 6.8.2-1, plasma-desktop 6.8.2-1, kwin 6.8.2-2, libplasma 6.8.2-1, KF6 6.31.0, Qt 6.12.0, layer-shell-qt 6.8.2-1 | спецификация 10.4.1 (проверено по репозиториям Manjaro 2026-11-27) | ожидаемые версии — **не подтверждены на машине** |
| Версии инструментов (`kpackagetool6 --help`, `plasma-interactiveconsole`), тип сессии, systemd-юнит | — | **NOT TESTED** — снять скриптом `tests/s1/s1-env-collect.sh` |

### 1.3. Разделение сред

Все статические проверки в этом отчёте выполнены в среде разработки
(§ 1.1) и повторимы (`python3 tests/validate.py`, `jq`). Все runtime-
проверки относятся к целевой среде (§ 1.2) и либо ожидают выполнения kit'а
(NOT TESTED), либо опираются на сообщение пользователя (USER CONFIRMATION,
§ 2). Нигде в отчёте результаты этих сред не смешиваются.

---

## 2. Сводка результатов (13.2 Summary of results)

### 2.1. Что подтверждено сообщением пользователя

Сообщение: «пакет установлен на Manjaro KDE Plasma и панель AeroDock
появляется». Из него **действительно следует** (runtime, частично):

1. kpackagetool6-установка прошла и пакет обнаруживается Plasma
   (PluginLoader нашёл KPackage) — часть S1.1;
2. QML-сцена загрузилась, корень `ContainmentItem` принят (иначе plasmashell
   выдал бы ошибку «The root item … must be of type ContainmentItem» и
   панели бы не было) — часть S1.1;
3. Containment был создан и отрисован панелью Plasma — значит, для него
   был создан нативный `PanelView` (другого механизма показа Panel-
   containment не существует) — часть S1.2/S1.3;
4. панель не зависит от P1-апплета `com.aerodock.plasma` (это отдельный
   пакет с другим ID).

### 2.2. Что сообщение пользователя НЕ подтверждает (остаётся проверить)

- каким механизмом создана панель (Add Panel меню? скрипт?) — не зафиксировано;
- identity инстанса: что видимая панель — это containment с
  `plugin=org.aerodock.panel` (scripting-API `panel.type`, appletsrc);
- полный цикл: создание через `new Panel("org.aerodock.panel")`,
  перечисление `panels()`, присутствие в `knownPanelTypes`;
- нативность поведения на Wayland: struts (maximized-окно не заезжает под
  панель), поведение fullscreen-окна (ожидаемо МОЖЕТ перекрывать — см. § 3);
- persistия: переживает ли панель рестарт plasmashell / logout-login / reboot;
- чистое удаление инстанса без ущерба для других панелей;
- логи: отсутствие критических ошибок (логов никто не смотрел);
- версии целевой среды (§ 1.2).

### 2.3. Что сделано в рамках S1 (без изменения продукта)

- Подготовлен **runtime-validation kit** `tests/s1/` (см. § 4.3): резервное
  копирование конфигурации, сбор окружения, верификация установленного
  пакета, перечисление панелей, создание/удаление тестового инстанса,
  рестарт plasmashell, сбор логов. Kit прогнан в среде разработки в
  режиме симуляции (фейковые Plasma-конфиги, фейковый kpackagetool6) — все
  сценарии отработали корректно, включая защитные отказы.
- Скриптовый API Plasma сверен с официальной документацией
  (develop.kde.org/docs/plasma/scripting/api): `panels()`, `panelById()`,
  `panelIds`, `knownPanelTypes`, `Panel.type` (plugin id инстанса),
  `Applet.remove()`, `new Panel`, значения `hiding`/`lengthMode`/`alignment`.
- Секция S1 в `tests/validate.py` (68 новых проверок, итог 178).
- **Пакет `panel/org.aerodock.panel` не изменён ни на байт** — S1 не
  потребовала ни одного исправления (см. § 5).

---

## 3. Матрица тестов (13.3 Test matrix)

Обозначения статусов: **PASS** — проверка реально выполнена (среда
разработки, статика); **USER CONFIRMATION** — runtime-факт от пользователя
или проверка, которую выполнит пользователь kit'ом; **NOT TESTED** — не
выполнено нигде, ожидает целевой системы. Окружение: dev = Debian 13
(статика), target = Manjaro Plasma 6 Wayland (runtime).

| # | Test | Expected result | Status | Env | Метод / команда | Evidence | Notes |
|---|------|-----------------|--------|-----|-----------------|----------|-------|
| 1 | Package recognition | Plasma recognizes `org.aerodock.panel` | **USER CONFIRMATION (частично)** + статика PASS | dev + target | статика: `validate.py`, `jq`; target: `tests/s1/s1-verify-package.sh` | пакет загружен, панель появилась (пользователь); статика — § 4.1 | полное подтверждение: `kpackagetool6 -l` + метаданные установленной копии |
| 2 | Containment type | `Panel` | **PASS (статика)**; runtime — USER CONFIRMATION | dev + target | `jq -r '."X-Plasma-ContainmentType"' metadata.json`; на target — п.1 kit'а | `"Panel"` (§ 4.1) | runtime-подтверждение — поведение панели; литерал `CustomPanel` отсутствует (проверка S1-06) |
| 3 | QML root | `ContainmentItem` | **PASS (статика)**; runtime — USER CONFIRMATION | dev + target | `validate.py` S0-03; на target — верификация установленного main.qml | корень `ContainmentItem` (§ 4.1); появление панели подтверждает загрузку QML | — |
| 4 | Independent creation | Собственный инстанс панели создаётся | **USER CONFIRMATION (частично)**; скриптовое создание — NOT TESTED | target | `new Panel("org.aerodock.panel")` через DBus | панель существует (визуально) | механизм создания текущей панели неизвестен; проверка kit'ом: `s1-create-test-panel.sh` |
| 5 | Native PanelView | PanelView существует для AeroDock | **USER CONFIRMATION (визуально)**; доказательно — NOT TESTED | target | `panels()`/`panel.type` + группа `[PlasmaViews][Panel N]` в plasmashellrc + struts | панель видна на краю экрана | «видимая панель ⇒ PanelView» следует из архитектуры; kit собирает прямые доказательства (§ 6, шаги 4–6) |
| 6 | Add Panel menu | AeroDock в списке типов панелей | **NOT TESTED** (возможно, уже подтверждено — см. Notes) | target | вручную: Edit Mode → Add Panel | — | если текущая панель создана через меню — сообщить это; `NoDisplay` в метаданных отсутствует (проверено статически) |
| 7 | Wayland integration | Нативное поведение панели (struts, слой) | **NOT TESTED** | target | максимизировать окно; наблюдение work-area | — | критерий PASS: maximized-окно не заезжает под панель (Always Visible) |
| 8 | Ordinary-window behavior | Согласуется с режимом видимости PanelView | **NOT TESTED** | target | максимизировать обычное окно | — | вместе с № 7 |
| 9 | Fullscreen behavior | Соответствует документированному порядку слоёв KWin | **NOT TESTED** | target | F11 в приложении | — | fullscreen-окно **может** перекрывать панель — это ожидаемое поведение KWin (ActiveLayer выше панелей), НЕ дефект |
| 10 | Persistence | Переживает рестарт plasmashell | **NOT TESTED** | target | `tests/s1/s1-restart-plasmashell.sh` | — | script сам сравнивает множества id панелей до/после |
| 11 | Configuration | Containment-инстанс корректно восстанавливается | **NOT TESTED** | target | `[Containments][N]` с `plugin=org.aerodock.panel` в appletsrc до/после рестарта | — | шаг 4 kit'а (s1-list-panels.sh) |
| 12 | Removal | Удаляется только намеченный инстанс AeroDock | **NOT TESTED** | target | `tests/s1/s1-remove-test-panel.sh <id>` | — | защита: refuse, если `plugin != org.aerodock.panel` (проверено симуляцией, § 4.3) |
| 13 | Other panels | Не затронуты | **NOT TESTED** | target | сравнение перечня панелей до/после удаления | — | входит в вывод шага 12 kit'а |
| 14 | Runtime logs | Нет критических ошибок plugin/QML | **NOT TESTED** | target | `tests/s1/s1-collect-logs.sh` | — | пользователь ошибок не сообщал, но логи никто не собирал |
| 15 | Статика: контракт S0 (110 проверок) | Все прежние проверки зелёные | **PASS** | dev | `python3 tests/validate.py` | § 4.1 | S0-пакет не изменён |
| 16 | Статика: контракт S1 kit'а (68 проверок) | Kit присутствует и безопасен по построению | **PASS** | dev | `python3 tests/validate.py` | § 4.1 | shebang/strict-mode, guard удаления, запрет CustomPanel, секции отчёта |
| 17 | Статика: parity repo ↔ GitHub main | Локальное зеркало = `main` до начала S1 | **PASS** | dev | blob-SHA `tests/validate.py` = `9c39e97d…` | § 4.2 | работа велась от подтверждённого состояния |
| 18 | Статика: API kit'а | Только верифицированные вызовы/значения scripting API | **PASS** | dev | сверка с develop.kde.org/docs/plasma/scripting/api | § 4.2 | `Panel.remove()`, `panelById`, `knownPanelTypes`, `hiding`-значения |
| 19 | Симуляция kit'а (без Plasma) | Сценарии корректны и безопасно деградируют | **PASS** | dev (симуляция) | фейковые конфиги + фейковые kpackagetool6/kreadconfig6 | § 4.3 | backup ×2 без перезаписи; guard REFUSED; graceful degradation |

Ни один пункт не помечен FAIL. Ни один runtime-пункт не помечен PASS на
основании только статической проверки — статические результаты вынесены в
отдельные строки (№ 15–19).

---

## 4. Доказательства (13.4 Evidence)

### 4.1. Статические проверки (среда разработки, воспроизводимо)

Полный прогон структурного валидатора (секция S1 добавлена в этой стадии):

```
$ python3 tests/validate.py
…
OK: all 178 checks passed.
```

(до добавления S1_REPORT.md прогон показывал ровно одну ожидаемую ошибку
отсутствия отчёта — контракт S1-01 сработал как положено).

Метаданные S0-пакета (jq):

```
$ jq -e '.KPlugin.Id, .["X-Plasma-ContainmentType"]' panel/org.aerodock.panel/metadata.json
"org.aerodock.panel"
"Panel"
```

Запретные литералы:

```
$ grep -rn "CustomPanel" panel/ tests/
(нет совпадений — exit 1 от grep)
```

### 4.2. Parity и верификация API

- `git hash-object tests/validate.py` = `9c39e97db6cd0ffa79d24b7d722218a24b9893b2`
  — совпадает с blob-SHA файла на GitHub `main` (получен через GitHub API) —
  локальное зеркало идентично `main` до начала S1.
- Скриптовый API Plasma сверен 2026-11-28 с официальной документацией
  https://develop.kde.org/docs/plasma/scripting/api :
  `panels()`, `panelById(int id)`, `panelIds`, `knownPanelTypes`
  («useful to check if a Panel type is available on the system before
  trying to construct one»), `Applet.type` («the plugin type of this
  applet, same value as X-KDE-PluginInfo-Name»), `Applet.remove()`
  («deletes this panel and all widgets inside of it»), конструктор
  `new Panel`, свойства `hiding` = `none`/`autohide`/`dodgewindows`/
  `windowsgobelow`, `lengthMode` = `fill`/`fit`/`custom` (since 6.0).
  Эти же факты независимо подтверждены исследованием исходников
  plasma-workspace в спецификации (10.2.3, 10.2.6).
- Метод DBus: `org.kde.plasmashell` `/PlasmaShell`
  `org.kde.PlasmaShell.evaluateScript(QString)` — спецификация (10.2.3,
  пункт «DBus») + xml-файл интерфейса в plasma-workspace
  (shell/dbus/org.kde.PlasmaShell.xml).

### 4.3. Симуляция kit'а в среде разработки (без Plasma)

Создана фейковая среда: `$HOME` с образцами `plasmashellrc` и
`plasma-org.kde.plasma.desktop-appletsrc` (containment 3 =
`org.aerodock.panel`, containment 7 = `org.kde.panel`), фейковые
`kpackagetool6` и `kreadconfig6`, фейковый установленный пакет. Результаты:

| Сценарий | Результат |
| --- | --- |
| `s1-backup-config.sh` × 2 запуска | два раздельных timestamp-бэкапа, перезаписи нет, sha256 зафиксирован |
| `s1-list-panels.sh` | секция [1] корректно деградировала (нет DBus); секции [2]–[3] корректно извлекли `[Containments][3] plugin=org.aerodock.panel` и группу `[PlasmaViews][Panel 3][Horizontal 1920]` |
| `s1-verify-package.sh` | полный проход: листинг, путь, jq-метаданные, корень QML (строка 16: `ContainmentItem {`), отсутствие CustomPanel, «IDENTICAL to the repository copy» |
| `s1-remove-test-panel.sh 7` (не-AeroDock) | **REFUSED** (plugin=`org.kde.panel`), exit 1, ничего не тронуто |
| `s1-remove-test-panel.sh 3` (AeroDock) | guard OK → дальше graceful-сообщение об ошибке DBus → конфиг-проверка сообщила, что containment ещё существует |
| `s1-create-test-panel.sh`, `s1-eval.sh` | при недоступном DBus — внятные сообщения и подсказка `plasma-interactiveconsole`, exit 0/1 семантически корректны |

Найденный и исправленный при симуляции дефект kit'а (до публикации ветки):
шаблон извлечения id `[0-9]\+$` не мог сработать — строка `[Containments][3]`
заканчивается на `]`; заменён на `grep -o '[0-9][0-9]*'`.

### 4.4. Пользовательское runtime-подтверждение (цитата)

> «Пакет сгенерирован на стадии S0 установлен пользователем на его
> Manjaro KDE Plasma-системе, и пользователь подтвердил, что панель
> AeroDock появляется.»

Интерпретация — строго § 2.1 (что подтверждает) и § 2.2 (что не
подтверждает). Скриншотов/логов к сообщению не прилагалось; версии
целевой среды не зафиксированы.

---

## 5. Проблемы и исправления (13.5 Problems and fixes)

1. **Продуктовый код: изменений не потребовалось.** Ни один файл
   `panel/org.aerodock.panel` и `package/` (P1) не изменён — валидация
   не выявила структурных блокеров. Все добавления стадии — тестовые
   утилиты и документация (`tests/s1/`, `S1_REPORT.md`, секция S1 в
   `tests/validate.py`, `.gitignore`, запись в `CHANGELOG.md`).
2. **Дефект kit'а, найденный симуляцией** — неверный grep-шаблон извлечения
   id (см. § 4.3). Исправлен до коммита; повторная симуляция зелёная.
3. **Унаследованные замечания S0 (не блокируют S1):**
   - `AERODOCK_TECHNICAL_SPEC.md` отсутствует в репозитории (S0, § 7.1);
     S1 выполнялась по тексту задания и спецификации, переданной вне репо.
   - `README.md` (строка статуса «P1.1») не обновлялся со времён S0 —
     обновление выходит за объём валидационной стадии, отложено до S2.
   - приёмочные on-target тесты P1/P1.1 остаются pending (унаследовано).
4. **Отчётливо зафиксированное ограничение:** среда разработки не имеет
   Plasma — runtime-приёмка невозможна без целевой машины (§ 1.1). Это
   ограничение этапа, а не дефект продукта; kit и процедура § 6 закрывают
   его на стороне пользователя.

Откат изменений стадии: ветка `test/aerodock-s1-runtime-validation`
изолирована; `main` не затронут; удаление ветки полностью устраняет все
изменения S1 (продуктовые файлы не менялись вовсе).

---

## 6. Действия пользователя на Manjaro (13.6 User actions required)

Все шаги безопасны и обратимы. Ничего не удаляется; рестарт plasmashell —
только по явному подтверждению (шаг 7). Полное время ~15 минут.

> Все команды kit'а ниже выполняются в форме `bash tests/s1/<скрипт>.sh`
> (запуск через `bash` не зависит от exec-бита после клонирования).

**Подготовка (однократно):**

```bash
git fetch origin
git checkout test/aerodock-s1-runtime-validation
# (если пакет ещё не установлен — установить, как в S0:)
# kpackagetool6 -t Plasma/Applet -i panel/org.aerodock.panel
```

**Шаг 1 — бэкап конфигурации (обязательно перед всеми тестами):**

```bash
bash tests/s1/s1-backup-config.sh
```
PASS-критерий: два файла `*.aerodock-s1.<stamp>.bak` созданы.

**Шаг 2 — окружение:** `bash tests/s1/s1-env-collect.sh`
→ `tests/s1/results/s1-env.txt`. Пришлите файл целиком (он и закроет § 1.2:
Plasma/KWin/Qt версии, тип сессии, наличие инструментов).

**Шаг 3 — установленный пакет:** `bash tests/s1/s1-verify-package.sh`
PASS-критерии: пакет в `kpackagetool6 -l`; `X-Plasma-ContainmentType =
Panel`; корень `ContainmentItem`; `CustomPanel` отсутствует; копия
идентична репозиторию.

**Шаг 4 — текущие панели (включая существующую AeroDock):**
`bash tests/s1/s1-list-panels.sh`
PASS-критерии: в `[1]` строка `knownPanelTypes includes org.aerodock.panel:
YES`; среди панелей есть `panel id=NN type=org.aerodock.panel`; в `[3]` —
группы `[PlasmaViews][Panel NN]`.
Если DBus-вывод не появился — запустите те же JS из
`plasma-interactiveconsole` (вставить содержимое
`tests/s1/js/s1-inspect-panels.js`) и приложите скриншот/текст.

**Шаг 5 — меню Add Panel (GUI):** ПКМ по рабочему столу → Edit Mode (или
«Добавить панель») → в списке типов панелей должен быть **AeroDock**
(иконка `preferences-desktop`, описание «Independent floating Dock…»).
Зафиксируйте: (а) присутствует ли; (б) создаётся ли панель при выборе;
(в) **каким способом была создана ваша текущая панель AeroDock** (если
помните) — это закроет строку № 6 матрицы.
Созданную таким образом лишнюю панель можно удалить штатно (ПКМ по панели
→ Remove Panel) — либо шагом 6.

**Шаг 6 — скриптовое создание и безопасное удаление (замкнуть цикл):**

```bash
bash tests/s1/s1-create-test-panel.sh     # записать напечатанный id=NN
bash tests/s1/s1-remove-test-panel.sh NN # удалить только этот инстанс
```
PASS-критерии: «CREATED test panel id=NN type=org.aerodock.panel»; после
удаления — `[Containments][NN]` исчез из appletsrc; перечень остальных
панелей не изменился; пакет остался установлен (`kpackagetool6 -l`).

**Шаг 7 — persistия (рестарт plasmashell; панели мигнут):**

```bash
bash tests/s1/s1-restart-plasmashell.sh   # спросит подтверждение [y/N]
```
PASS-критерии: «identical panel id sets» (те же id, без дубликатов и потерь);
панель AeroDock снова видна; по желанию — проверьте также logout/login
(полный выход и вход в сеанс).

**Шаг 8 — поведение окон (GUI, наблюдение):**
(а) откройте и разверните обычное окно — оно не должно заезжать под панель
AeroDock (режим Always Visible / struts);
(б) переведите окно в fullscreen (F11) — fullscreen **может перекрывать**
панель; это ожидаемое поведение KWin (ActiveLayer выше слоя панелей),
записывается как «соответствует документированному порядку слоёв».

**Шаг 9 — логи:** `bash tests/s1/s1-collect-logs.sh`
→ пришлите `tests/s1/results/s1-journal.txt` (или его хвост) — критерий:
отсутствие критических ошибок, относящихся к org.aerodock.panel/QML.

**Что прислать обратно:** архив/содержимое `tests/s1/results/` + ответы по
пунктам 5–8 (да/нет + как именно) + версию `plasmashell --version`. После
этого матрица § 3 будет закрыта, вердикт пересчитан.

---

## 7. Итоговый вердикт (13.7 Final verdict)

## S1 BLOCKED

**Обоснование.** Все статические проверки стадии пройдены (178/178,
включая контракт самого kit'а), продукт не потребовал исправлений, и
пользовательское сообщение «панель появляется» уже частично подтверждает
ключевую архитектурную гипотезу (пакет загружается, containment живёт как
панель Plasma). Однако приёмочные критерии S1 (§ 15 задания: независимый
PanelView, создание поддерживаемым механизмом, Add Panel, persistия,
Wayland-интеграция, безопасное удаление, чистые логи) по определению
проверяются **на реальной целевой системе**, которая недоступна из среды
разработки. До выполнения процедуры § 6 и заполнения матрицы § 3 заявлять
`S1 PASSED` было бы ложью — поэтому честный вердикт: **S1 BLOCKED**
(заблокировано на выполнении целевых runtime-тестов; всё подготовлено).

**Что разблокирует стадию:** выполнить шаги 1–9 § 6 на Manjaro, прислать
результаты; при всех PASS вердикт будет пересмотрен в `S1 PASSED`
(или `S1 PASSED WITH MINOR ISSUES` при некритичных отклонениях);
при FAIL — стоп-линия и пересмотр архитектуры (fallback по спецификации).

**S2 (геометрия dock) не начинается** — ожидает явного подтверждения
пользователем результатов S1.
