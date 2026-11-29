# AeroDock — Отчёт по стадии S2 (Dock Geometry)

**Дата:** 2026-11-29
**Ветка:** `feature/aerodock-s2-geometry` (создана от `main` @ `d7edbdb` + merge финальных S1-правок из `test/aerodock-s1-runtime-validation` @ `a704586`)
**Контракт стадии:** преобразование работающей независимой панели `org.aerodock.panel` в компактный центрированный плавающий док — геометрия и базовая визуальная поверхность. Управление приложениями (TaskManager) — S3, финальный дизайн — S4.

**Статус кратко:** все статические проверки пройдены (241/241 PASS, включая проверки самого отчёта S2-08); первая runtime-приёмка 2026-11-29 выявила три дефекта геометрии (§14.9: окно не сжалось под контент, контент выше окна, плитки растянуты по ячейкам) — исправлены в этом же коммите (QML: явные `fillWidth/fillHeight: false`; кит: `p.height = 64` + переприменение геометрии). Вердикт: **S2 BLOCKED** (до повторного runtime-подтверждения исправления пользователем), статически — все контрактные пункты выполнены.

---

## 14.1. Implementation summary (модель геометрии и визуал)

### Четырёхслойная модель (по техспеке 10.2.2, подтверждено исходниками 6.8.3)

| Слой | Чем управляет | Значение S2 |
|---|---|---|
| Нативное окно `PanelView` | plasma-workspace (C++) | `location=bottom`, `alignment=center`, `lengthMode=fit`, `floating=true`, `hiding=none`; окно компактное, центрированное, с нативным 8px-зазором от края |
| Containment `org.aerodock.panel` | AeroDock (логика) | тот же, что в S0 — тип `Panel`, корень `ContainmentItem`, без изменений |
| Визуальный фон | AeroDock (QML) | собственный скруглённый полупрозрачный `Rectangle`; системный фон отключён через `Plasmoid.backgroundHints: NoBackground` |
| Контент-лейаут | AeroDock (QML) | временный ряд плейсхолдеров (S2.3); `implicitWidth` ряда → `Layout.preferredWidth` containment'а |

### Механика «fit» (трассировка plasma-workspace 6.8.3 + plasma-desktop 6.8.3)

1. Shell-пакет `org.kde.plasma.desktop` хостит containment в `views/Panel.qml`
   (проверено: `plasma-desktop/desktoppackage/contents/views/Panel.qml:275–304`).
2. `Binding { target: panel; property: "length" }` читает
   `containment.Layout.preferredWidth` (горизонтальная панель) — **только если
   `Layout.fillWidth` не задан**; при `fillWidth` в `panel.length` уходит ширина
   экрана. Поэтому в QML S2 `fillWidth`/`fillHeight` принципиально не заданы.
3. `PanelView::preferredSize()` (panelview.cpp:759–808) при
   `LengthMode::FitContent` строит окно размером
   `max(totalThickness, min(screenWidth, contentLength + floatingPaddings))` —
   окно сжимается под контент.
4. `geometryByDistance()` центрирует: `AlignCenter → moveCenter(screen.center())`
   (panelview.cpp:727–736).
5. `floating=true` → `fixedBottomFloatingPadding = 8` (views/Panel.qml:49–52;
   при themed floating-префиксе — margins SVG) — зазор между окном и краем
   экрана, прибавляется C++-стороной к геометрии окна.
6. `NoBackground` → все четыре `KSvg.FrameSvgItem` фона панели получают
   `imagePath: ""` (views/Panel.qml:155–180) — стандартный фон/тени исчезают.

### Как это выглядит

```
край экрана (низ)
  ↑ 8 px — нативный floating-зазор (PanelView, НЕ QML)
  ┌────────────────────────────────────┐ ← компактное окно PanelView
  │ margin ┌──────────────────────────┐│
  │ (QML)  │  ◔  ◔  ◔  ◔  ◔  (S2.3)  ││   ← ряд плейсхолдеров
  │        └──────────────────────────┘│
  └────────────────────────────────────┘
  длина окна = row.implicitWidth + 2·internalMargin
```

### Визуальная поверхность (S2.4)

Собственный `Rectangle` в containment: нейтральный тёмно-серый `#1b1d24`,
альфа 78 %, радиус 16 px (ограничен `min(w,h)/2`), тонкая светлая обводка
(альфа 0.12) для читаемости на любых обоях. Без blur, теней, шейдеров и
сторонних зависимостей — по требованию производительности (§16 restrictions).

## 14.2. Changed files (изменённые файлы)

| Файл | Статус | Назначение |
|---|---|---|
| `panel/org.aerodock.panel/contents/ui/main.qml` | изменён | вся S2-реализация: `NoBackground`, `Layout.preferredWidth/Height`, собственный фон, временный контент, ориентация (S2.6) |
| `tests/s2/js/s2-configure-geometry.js` | новый | S2.1: конфигурация существующей панели (по `type`, с отказом при неоднозначности) |
| `tests/s2/js/s2-create-dock.js` | новый | S2.1: создание нового дока с дефолтами (с guard'ом от дублей) |
| `tests/s2/js/s2-inspect-geometry.js` | новый | S2: runtime-инспекция геометрии всех панелей (read-only) |
| `tests/s2/s2-eval.sh` | новый | helper: JS через DBus `org.kde.PlasmaShell.evaluateScript` (тот же транспорт, что S1) |
| `tests/s2/s2-configure-geometry.sh` | новый | обёртка: бэкап конфигов (S1-скрипт) → применение геометрии |
| `tests/s2/s2-create-dock.sh` | новый | обёртка: бэкап → создание преднастроенного дока |
| `tests/s2/s2-verify-config.sh` | новый | верификация: runtime (scripting API) + persistия (kreadconfig6, `[PlasmaViews][Panel N]`) |
| `tests/s2/README.md` | новый | договор кита: prerequisites, сценарии, ожидаемые значения, модель геометрии |
| `.gitignore` | изменён | + `tests/s2/results/` |
| `tests/validate.py` | изменён | секция S2-01…S2-08 + пост-приёмочные проверки (итого 241) |
| `CHANGELOG.md` | изменён | запись стадии S2 |
| `S2_REPORT.md` | новый | этот отчёт |

Продуктовый пакет P1 (`package/`) не тронут: S2 меняет только panel-containment и тестовую инфраструктуру.

## 14.3. Panel configuration (конфигурация панели)

### Применённые значения (все строки сверены с сеттерами `shell/scripting/panel.cpp` 6.8.3)

| Свойство | Значение | C++-эквивалент | Ключ KConfig |
|---|---|---|---|
| `location` | `"bottom"` | `Plasma::Types::BottomEdge` + Horizontal formFactor | containment в appletsrc |
| `alignment` | `"center"` | `Qt::AlignCenter` | `alignment = 4` |
| `lengthMode` | `"fit"` | `LengthMode::FitContent` | `panelLengthMode = 1` |
| `floating` | `true` | `PanelView::floating` | `floating = 1` |
| `hiding` | `"none"` | `NormalPanel` | `panelVisibility = 0` |

Точность строк критична: сеттеры сравнивают посимвольно (CaseInsensitive);
неизвестная строка молча отброшена, панель останется в дефолте
(`FillAvailable`/`NormalPanel`). Использованы только значения из
подтверждённого набора.

### К существующей панели пользователя (создана в S1)

`bash tests/s2/s2-configure-geometry.sh` → скрипт:

```javascript
var targets = panels().filter(p => p.type === "org.aerodock.panel"); // упрощённо
// 0 найдено   → подсказка создать через s2-create-dock.sh
// >1 найдено  → REFUSED + печать всех id (явная процедура с panelById(id))
// ровно 1     → p.location="bottom"; p.alignment="center";
//               p.lengthMode="fit";  p.floating=true; p.hiding="none";
```

Идентификация — по `type` (возвращает plugin id, `Containment::type() →
pluginMetaData().pluginId()`), не по угаданному id. ID не хардкодится.
Перед применением shell-обёртка делает бэкап обоих конфигов Plasma
(S1-скриптом, без перезаписи существующих бэкапов).

### Для новых установок (дефолты)

`bash tests/s2/s2-create-dock.sh` → `js/s2-create-dock.js`:
создаёт `new Panel("org.aerodock.panel")` и сразу применяет те же пять
значений. Пока view не существует, сеттеры пишут напрямую в KConfig-группу
панели (`panelConfig().parent().writeEntry(...)`, panel.cpp:164–177,
260–311, 341–357), откуда их применяет `PanelView::restore()`
(panelview.cpp:813–870) при создании view — пользователю не нужно ничего
настраивать вручную после установки. Guard: при существующем AeroDock-инстансе
скрипт отказывается (REFUSED), дублей не будет.

### Persistия

Каждый сеттер `PanelView` немедленно пишет в `plasmashellrc`
(`[PlasmaViews][Panel <containmentId>]`: `panelLengthMode`, `alignment`,
`floating`, `panelVisibility` — panelview.cpp:205–215, 341–357, 829–861);
`restore()` читает их при старте Plasma. Геометрия переживает рестарт
plasmashell и перезагрузку. Настройки других панелей не затрагиваются:
конфигурируется только группа AeroDock-containment.

## 14.4. QML geometry (геометрия QML)

### Preferred size

```qml
Layout.preferredWidth:  verticalPanel ? Kirigami.Units.iconSizes.medium
                                         : dockRow.implicitWidth + 2 * internalMargin
Layout.preferredHeight: verticalPanel ? dockRow.implicitHeight + 2 * internalMargin
                                         : Kirigami.Units.iconSizes.medium
```

По оси длины — контент + оба внутренних отступа; по оси толщины —
нейтральное значение (реальную толщину окна определяет Plasma через
`panel.thickness`; QML лишь заполняет её через `anchors.fill: parent`).
`fillWidth`/`fillHeight` **не заданы никогда** — иначе `views/Panel.qml`
отдаст в `panel.length` размер экрана вместо preferred-значения.

### Content layout и background

- Ряд: `RowLayout { anchors.fill: parent; anchors.margins: internalMargin; spacing: placeholderSpacing }` — контент центрирован, поля одинаковы со всех сторон.
- Фон: `Rectangle { anchors.fill: parent; radius: dockCornerRadius; color: с альфой }` — независимая геометрия, ровно совпадает с окном containment.
- Три НЕ смешиваемых измерения отступов: (1) нативный floating-зазор 8 px — вне QML, управляется Plasma; (2) поля контейнера QML (`internalMargin` = `smallSpacing + 4` ≈ 8–10 px); (3) межиконный интервал ряда. Каждое — отдельная константа.

### Динамическое изменение и отсутствие циклов

Направление вывода размеров строго однонаправленное:

```
плейсхолдеры (фиксированные 48px) → dockRow.implicitWidth
  → Layout.preferredWidth containment
    → views/Panel.qml Binding → panel.length
      → PanelView::preferredSize() → геометрия окна
        → anchors containment (фон/ряд лишь ЗАПОЛНЯЮТ его)
```

Ни один узел не читает геометрию окна обратно в расчёт размеров контента:
`implicitWidth` ряда зависит только от детей, `preferredWidth` — только от
ряда и константы, фон/ряд привязаны к родителю якорями. Рекурсивных
зависимостей `implicit↔preferred↔background↔child` нет. Добавление/удаление
плейсхолдера (`placeholderCount`) меняет `implicitWidth` ряда → событийно
(без таймеров) обновляет `preferredWidth` → `panel.length` → окно; окно
остаётся центрированным (центрирование — сторона Plasma, на каждое
изменение длины `positionAndResizePanel()` пересчитывает `moveCenter`).

### Ориентация (S2.6)

Вся ориентационная логика изолирована в одном свойстве `verticalPanel`
(= `Plasmoid.formFactor === Vertical`) и двух тернарниках
`preferredWidth/Height`. Вертикальный режим не полируется (задача —
горизонтальный док внизу), но и не ломается: на боковом краю ряд
останется горизонтальным внутри вертикального контейнера — сознательное
ограничение, задокументировано в §14.7.

## 14.5. Runtime test results (результаты runtime-тестов)

Среда разработки Plasma-сессии не имеет (S1_REPORT §1.1); все runtime-тесты
выполняются пользователем на целевой машине (Manjaro, Plasma 6.8.2,
Wayland, Qt 6.12 — S1_REPORT §1.2). Матрица:

| # | Тест | Критерий PASS | Статус | Метод |
|---|---|---|---|---|
| 1 | Геометрия: низ+центр | панель внизу, по центру | **NOT TESTED** (runtime) / статика PASS | визуально + `bash tests/s2/s2-verify-config.sh` |
| 2 | Компактность нативного окна | окно ≠ вся ширина экрана; `s2-inspect-geometry.js`: `lengthMode=fit` | NOT TESTED / статика PASS | скрипт + `xeyes`/перетаскивание окна за зону дока — проходит ПОД ним? нет: struts выключены только в hide-режимах; при NormalPanel зона резервируется толщиной дока — проверить, что максимизированное окно не заезжает И что свободные области слева/справа от дока кликабельны рабочим столом |
| 3 | Ширина по контенту | 5 плейсхолдеров → ширина ≈ `5·48 + 4·spacing + 2·margin` | NOT TESTED | посчитать на экране / скриншот |
| 4 | Динамика | `placeholderCount` 5→8 (правка QML) → `kpackagetool6 -u` + рестарт plasmashell → ширина выросла, центр сохранён | NOT TESTED | процедура §15 |
| 5 | Внешний вид: фон | системный фон панели невидим; виден скруглённый полупрозрачный прямоугольник; отступы равномерны | NOT TESTED | визуально |
| 6 | Floating-зазор | виден зазор ~8 px между фоном дока и краем экрана | NOT TESTED | визуально/скриншот |
| 7 | Persistия | после `systemctl --user restart plasma-plasmashell.service` геометрия и настройки сохранены (`s2-verify-config.sh` обе секции) | NOT TESTED | скрипт до/после |
| 8 | Регрессия контейнмента | AeroDock остаётся независимой панелью: удаляется через контекстное меню Plasma; другие панели не изменены; в appletsrc `plugin=org.aerodock.panel` | NOT TESTED | S1-кит (§6 шаги 3–5) |
| 9 | Производительность | нет новых процессов/таймеров/анимаций (кроме нативной floatingness-анимации Plasma) | NOT TESTED (runtime) / статика PASS (S2-02: нет Timer; процесс — сам plasmashell) | `systemctl --user status plasma-plasmashell` — процесс один |

Пользовательское подтверждение S1 остаётся в силе: пакет установлен, панель
создана и работает — исходное состояние для S2-процедуры подтверждено.

## 14.6. Performance notes (производительность)

- **Новых процессов: 0.** Контент живёт в plasmashell (S1-факт).
- **Таймеры: 0** (проверка S2-02; единственный `Timer` рядом с панелью —
  дебаунс `touchingWindow` в самом shell `views/Panel.qml`, существует для
  любой панели Plasma и не относится к AeroDock).
- **Анимации: 0 добавленных.** Нативная `floatingness`-анимация PanelView
  (переход в/из floating) — стандартное поведение Plasma для любой
  floating-панели.
- **Эффекты: нет** blur/теней/шейдеров; фон — один `Rectangle` с альфой.
- **Скрытых объектов: нет** — все видимые элементы реальные; тестовые
  плейсхолдеры видимы и будут заменены в S3.
- **Пересчёт геометрии** — событийный (изменение `implicitWidth` ряда),
  без polling; один проход binding-цепочки на изменение контента.

## 14.7. Remaining limitations (отложено)

- Вертикальный док / выбор края пользователем — S5+ (сейчас только низ+центр; логика изолирована в `verticalPanel`).
- Управление приложениями, TaskManager, пины, контекстные меню — **S3** (плейсхолдеры S2.3 заменяются целиком: точка замены — единственный `RowLayout dockRow`).
- Итоговая дизайн-система AeroSuite (темы, hover/press-состояния, анимации, тултипы, размеры Kirigami) — S4; текущие константы (`internalMargin`, цвета, радиус) — минимальный набор S2.4.
- AutoHide/Dodge — вне S2 (`hiding="none"`; режимы реализованы PanelView, включаются значением `"autohide"`/`"dodgewindows"` в будущих стадиях).
- Настройки пользователя (KCM/ConfigGeneral для геометрии) — не реализованы: S2 конфигурирует скриптом; пользовательские переопределения переживут рестарт (persistия §14.3).
- Мультимонитор — работает нативно (PanelView/screenToFollow), UI-управление — S5+.

## 14.8. S3 readiness (готовность к S3)

Готово к интеграции `libtaskmanager`:

1. **Точка замены контента изолирована:** весь S2.3-контент — один
   `RowLayout dockRow` с `Repeater`; S3 заменяет модель на
   `TaskManager.TasksModel` и делегат на полноценный `TaskIcon`
   (P1-компоненты `package/contents/ui/` уже реализованы и проверены
   validate.py — переиспользуются после адаптации к containment-хосту).
2. **Модель размеров контент-агностична:** `preferredWidth` =
   `implicitWidth` ряда + константы — рост/убывание числа задач меняет
   длину окна автоматически; центрирование и fit не требуют изменений.
3. **Фон и отступы не зависят от контента** — фон/обводка/радиус
   переживут замену контента без правок.
4. **Контракт containment неизменен** (`Panel`/`ContainmentItem`/метаданные) —
   переустановка пакета не ломает существующий инстанс и его геометрию
   (persistия plasmashellrc привязана к containment id).
5. Открытый S3-вопрос (за пределами S2): интеракция клика по делегату в
   Wayland-сессии (`requestActivate` подтверждён техспекой 10.3 №15).

---

## 14.9. Runtime-дефекты по итогам приёмки 2026-11-29 (пост-анализ скриншота)

Пользователь прислал скриншот дока после выполнения S2-кита. Пиксельный
анализ полосы 1366×60 (два файла побайтово идентичны — один кадр) и
сверка с исходниками Plasma 6.8.3 (проверено: master в этих местах не
отличается) выявили ТРИ первопричины, наложившиеся друг на друга.

### Измерения (по скриншоту)

| Параметр | Измерено | Ожидалось |
|---|---|---|
| Окно/капсула по X | 1342 px (x=12..1353) | ~276 px (fit-content) |
| Шаг центров 5 плиток | 267.5 px, центры 40/308/574/842/1110 | 52 px (48 плитка + 4 зазор) |
| Видимая высота плиток | 38 px из 48 (y=8..45) | 48 px целиком |
| Цвет капсулы | (22,25,39) = `#1b1d24`@78% над обоями (3,11,51) — совпадение с моделью до 1/255 | — |
| Растяжка плиток | ячейки ~263 px: 5 плиток 48 px в равных ячейках `(1326-4·4)/5` | плитки фиксированы 48 px |

### Первопричины (подтверждены исходниками)

**D1 — окно не сжалось под контент (`lengthMode` не применён как `fit`).**
`views/Panel.qml:293-300`: при истинном `Layout.fillWidth` в `panel.length`
уходит ширина экрана. Скрипт S2 мог примениться ДО создания view
(`new Panel(...)` в `s2-create-dock.js` сеттеры пишут в конфиг-группы
Panel, а `PanelView::restore()` panelview.cpp:861 читает `panelLengthMode`
с дефолтом **FillAvailable** — и его перезапись могла проиграть гонку с
созданием view). Результат: окно = экран − 2×12 px (floating-отступы).

**D2 — контент выше окна.** Толщина окна управляется ТОЛЬКО
`PanelView::setThickness` (конфиг `[PlasmaViews][Panel N][Defaults]`
`thickness`, panelview.cpp:272-281, 851); QML `Layout.preferredHeight`
на неё НЕ влияет — containment всё равно растягивается якорями на
`panel.thickness` (`containmentParent`, Panel.qml:366-369). В ките S2
`p.height` не задавался вовсе → окно осталось дефолтной толщины
(~44 px прилегающая / ~38 px floating — меньше при плавании, что и
объясняет «плавает — объекты меньше, прилегает — появляется часть»).

**D3 — RowLayout растянул плитки по равным ячейкам.** `anchors.fill:
parent` на `dockRow` при ширине 1326 px: Qt Layouts распределяют лишнее
пространство поровну между ячейками без `Layout.maximumWidth` у делегатов.
Отсюда «непонятные объекты» — это те же плитки, разнесённые на 267 px,
каждая в своей гигантской ячейке.

### Разбор решения (за/против, как на ревью)

| Вариант | За | Против | Вердикт |
|---|---|---|---|
| A. Только QML: `fillWidth/fillHeight: false` явно | Лечит D1 при `fill`-моде; паттерн stock-панели (`containments/panel/main.qml:29-34` — явный bool-биндинг); самодостаточно | Не лечит D2 (толщину QML не контролирует) и не лечит D1, если `lengthMode` остался `fill` | ✅ принял (необходимая часть) |
| B. Только скрипт: `p.height = 64` + переприменение геометрии | Лечит D2 полностью; применяется мгновенно при живом view; persistится | Не лечит D3 (плитки всё равно растянутся, если окно широкое) и полагается на то, что пользователь запустит скрипт | ✅ принял (необходимая часть) |
| C. Уменьшить плитки до высоты окна | Быстро, одна константа | Лечит симптом, не причину; при любом изменении толщины опять обрезка; плитки 48 px — контракт S2.3 (крупные тач-цели) | ❌ отклонён |
| D. Убрать `anchors.fill` у `dockRow`, якорить по центру | Лечит D3 в лоб | Ломает модель «контент определяет preferredWidth» (implicitWidth ряда при anchors теряет смысл); расходится с stock-паттерном | ❌ отклонён (D3 уходит сам после D1: окно сожмётся до 276 px, лишнего пространства не останется) |
| E. Задать `Layout.maximumWidth: placeholderSize` у делегатов | Добивает D3 гарантированно | Избыточно при A+B; лишняя связь на будущее S3 (у задач ширина варьируется) | ⏸ отложено до S3 (вернётся с делегатом задач) |

**Итоговое решение (A+B):** QML — явные `Layout.fillWidth/fillHeight:
false` и честный `Layout.preferredHeight` = контент (толщину окна QML
не «притворяется» знающей); кит — `p.height = 64` (48 + 2×8) в обоих
JS-скриптах, напоминание переприменить геометрию после создания view,
`thickness` в verify-скрипте. Число проверок валидатора 238 → 241
(S2-02: явные false ×2, S2-03: `p.height = 64`).

## 15. Процедура runtime-приёмки на целевой машине (~10 минут)

Все шаги обратимы; перед конфигурацией кит сам создаёт бэкапы конфигов.

```bash
cd AeroDock && git checkout feature/aerodock-s2-geometry
kpackagetool6 -t Plasma/Applet -u panel/org.aerodock.panel   # S2-QML в систему

# 1) применить геометрию к СУЩЕСТВУЮЩЕЙ панели (созданной в S1):
bash tests/s2/s2-configure-geometry.sh
#    ...или, если панель была удалена, создать новую с дефолтами:
# bash tests/s2/s2-create-dock.sh

# 2) проверить (runtime + persistия):
bash tests/s2/s2-verify-config.sh
#    ожидание: location=bottom alignment=center lengthMode=fit floating=true
#              hiding=none height=64
#    и panelLengthMode=1 alignment=4 floating=1 panelVisibility=0
#    thickness=64 (группа [Defaults])
#
#    ВАЖНО (§14.9): если lengthMode=fill или окно во весь экран —
#    геометрия применялась до создания view: просто повторно выполните
#    bash tests/s2/s2-configure-geometry.sh (теперь панель уже живая,
#    значения применятся мгновенно и persistнутся)

# 3) динамика ширины: в panel/.../main.qml поменять placeholderCount: 5 -> 8,
kpackagetool6 -t Plasma/Applet -u panel/org.aerodock.panel
systemctl --user restart plasma-plasmashell.service   # (подтверждение см. S1-кит)
#    ожидание: док стал шире, остался по центру; геометрия пережила рестарт (п.7)

# 4) регрессия: другие панели не тронуты; удаление через контекстное меню работает
```

Прислите вывод `s2-verify-config.sh` (обе секции), скриншот дока и результат
проверки динамики — вердикт `S2 BLOCKED` будет пересмотрен на
`S2 PASSED` / `PASSED WITH MINOR ISSUES`.

## 16. Вердикт

**S2 BLOCKED** — статически все пункты контракта выполнены (241/241 PASS:
S2-01 наличие кита, S2-02 QML-контракт, S2-03 верифицированные строки API,
S2-04 безопасность кита, S2-05 строгие режимы, S2-06 бэкапы, S2-07
двойная верификация, S2-08 договор отчёта; пост-приёмочные проверки §14.9
добавлены). Первая runtime-приёмка (2026-11-29) выявила три дефекта
геометрии — разобраны и исправлены в §14.9; ожидается повторная
runtime-приёмка по §15 на целевой Manjaro-машине. Ключевой риск стадии
(«компактность именно нативного окна, а не прямоугольник внутри
полноширинной панели») закрыт архитектурно: длина окна управляется
`lengthMode=fit` + `Layout.preferredWidth`, а не отрисовкой.
