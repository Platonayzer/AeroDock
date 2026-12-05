/*
    SPDX-FileCopyrightText: 2026 AeroDock contributors
    SPDX-License-Identifier: GPL-3.0-or-later

    AeroDock — Panel containment UI.
    Geometry: stage S2, kit version S2-KIT-V3 (2026-12-02, adaptive
    tiles — runtime-accepted on the target machine; the clamp itself is
    unchanged since S3.2 put real application icons into the tiles).
    Model: stage S3.1 — production TasksModel configuration and
    pinned-launcher persistence (the two riskiest assumptions were
    validated at source level in the S3.0 spike report; see
    S3.1_REPORT.md for the full API evidence table).
    Visuals: stage S3.2 — the placeholder tile VISUALS are replaced by
    the real delegate, contents/ui/TaskIcon.qml: themed application
    icons from the model's `decoration` role plus restrained state
    indicators (running dot, active highlight, minimized dimming,
    attention bar, group badge, lazy startup spinner). TaskIcon is a
    pure leaf: the delegate below extracts the model roles and passes
    plain properties in.
    Interaction: stage S3.3 — the delegate below owns the mouse
    interaction. Two TapHandlers forward the delegate's CURRENT row
    and its live model data to the ported upstream dispatcher
    (contents/code/TaskTools.js), which derives every model index at
    click time through tasksModel.makeModelIndex() and drives only
    the model's native request methods: left click launches a
    pinned launcher, activates an inactive or minimized window,
    minimizes the active window, and cycles or most-recently-used
    activates grouped windows; middle click and Shift+left click
    request a new application instance. TaskIcon.qml itself stays the
    pure visual leaf of S3.2 (byte-untouched).
    Context menu: stage S3.4 — a third, right-button TapHandler on
    the delegate opens the context menu (pin / unpin / reorder the
    pinned launchers): the menu is created lazily per click from
    the taskMenuComponent below, destroys itself when it closes, and
    identifies applications only through their launcher URLs plus
    the model's own native launcher methods (requestAddLauncher,
    requestRemoveLauncher, launcherPosition, move, syncLaunchers —
    contents/ui/TaskContextMenu.qml, the S3.4 contract). Stage S3.5
    extends the same menu with window management: a running window
    gets Activate Window / Close Window, a grouped application gets
    its individual windows listed (activate / close each) plus
    Close All Windows behind a confirmation submenu — all through
    the dispatcher's S3.5 window helpers (TaskTools.js: the open-time
    window snapshot and the action-time window resolution by the
    transient window id; the menu itself never resolves an index).
    The wheel, drag-and-drop, tooltips and the S4 group popups remain
    later stages.

    The containment keeps the S0 contract (root type ContainmentItem,
    package org.aerodock.panel, type Panel) and the S2 geometry model:

      * the native PanelView window is made compact and centered by the
        panel scripting configuration (tests/s2/s2-configure-geometry),
        NOT from QML — Plasma owns the window;
      * this QML only reports the desired content length through
        Layout.preferredWidth (horizontal) / Layout.preferredHeight
        (vertical). views/Panel.qml of the shell package forwards that
        value to PanelView.length, and with lengthMode "fit" the window
        hugs the content;
      * Layout.fillWidth/fillHeight are set EXPLICITLY to false: when they
        evaluate truthy, views/Panel.qml of the shell package feeds the
        full screen size into panel.length instead of the preferred size
        (verified in plasma-desktop 6.8.3 views/Panel.qml:275-304; the
        stock panel does the same explicit-boolean pattern);
      * the background is drawn here (rounded, translucent) and the
        system panel background is disabled via
        Plasmoid.backgroundHints: NoBackground — the standard
        FrameSvg background then gets an empty imagePath in the shell
        Panel.qml;
      * stage S3.1 replaced the fixed placeholder tile count with the
        real task data: the centered Row below is now driven by exactly
        one TaskManager.TasksModel — the S2 sizing chain is untouched,
        the tiles are simply model rows now. Stage S3.2 then replaced
        the placeholder tile VISUALS with the real TaskIcon delegate:
        still one tile per model row, now rendering the row's themed
        application icon and state indicators (see TaskIcon.qml).
        Stage S3.3 then made those tiles interactive (launching,
        window activation, new-instance gestures — the TapHandlers in
        the delegate), stage S3.4 gave them a right-click context
        menu for pinning, unpinning and reordering the pinned
        launchers, and stage S3.5 extended that menu with the window
        actions: per-window activate / close, the grouped-window list
        and Close All Windows (the taskMenuComponent +
        openTaskContextMenu() below, with the menu itself in
        TaskContextMenu.qml and the window logic in TaskTools.js).

    S3.1 model contract (S3_IMPLEMENTATION_PLAN § 6.2, § 8, § 10.6):

      * exactly ONE TasksModel per panel instance, owned by the
        containment root — the single source of truth for pinned
        launchers and running windows; no proxy models of our own, no
        per-delegate models, no custom window tracking, no C++;
      * pinned launchers persist through KConfig XT
        (Plasmoid.configuration.pinnedLaunchers, group [Pinned],
        contents/config/main.xml) and are kept in two-way sync with
        TasksModel.launcherList by exactly two handlers below; there is
        no third representation of the list anywhere;
      * the Repeater is attached to the model only AFTER the persisted
        launcher list is applied (upstream churn-control order);
      * everything is event-driven: model signals only — no timers, no
        polling, no extra processes, no repeated serialization.

    Sizing model (horizontal panel, the S2 target):
        tileEdge             = clamp(thickness - 2*internalMargin, 8, 48)
        Layout.preferredWidth  = row.implicitWidth + 2 * internalMargin
        Layout.preferredHeight = tileEdge + 2 * internalMargin
        window thickness     = panel.thickness (set by Plasma via the
                               scripting `height` property / the
                               [Defaults] config; the QML only reports
                               the content height it needs).

    There is no circular dependency: the tile edge reads the window
    thickness (owned by Plasma) but only to shrink the content so it
    FITS; the row implicit size derives only from its children; the
    window length derives from preferredWidth; the background and the
    row are anchored to the containment size, which is driven by the
    window. Making the panel thicker grows the tiles toward the 48px
    cap; making it thinner shrinks them instead of clipping.
*/

import QtQuick
import QtQuick.Layouts

import org.kde.kirigami as Kirigami
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.plasmoid

// S3.1: versionless, namespaced — the exact import used by the shipped
// Plasma 6.8 task manager applet (plasma-desktop
// applets/taskmanager/qml/main.qml:20).
import org.kde.taskmanager as TaskManager

// S3.3: the ported upstream interaction dispatcher (the same relative
// import the plasma-desktop task manager uses for its TaskTools.js):
// activateTask (left click) and requestNewInstance (middle click,
// Shift+left click).
import "../code/TaskTools.js" as TaskTools

ContainmentItem {
    id: root

    // ---- The single TasksModel (S3.1) ---------------------------------------
    // Exactly ONE TasksModel for this panel instance, owned by the
    // containment root (S3_IMPLEMENTATION_PLAN § 6.1–§ 6.2). Internally it
    // already assembles the whole model chain (a lazily created
    // LauncherTasksModel, a Concatenate/Filter/Grouping proxy chain and the
    // process-wide statics), so AeroDock adds no model of its own.
    //
    // Every property below is verified against plasma-workspace 6.8
    // tasksmodel.h (plan § 7.1) and follows the dock semantics of plan
    // § 6.2 / § 9.1 — the same combination the upstream icons-only task
    // manager uses (plasma-desktop applets/taskmanager/qml/main.qml:173-186).
    TaskManager.TasksModel {
        id: tasksModel

        // Dock semantics.
        sortMode: TaskManager.TasksModel.SortManual   // the pin order IS the user order
        separateLaunchers: true                       // pinned section stays leading and intact
        launchInPlace: true                           // a running pinned app keeps its pinned slot
                                                       // (the P1 omission, corrected — plan § 9.1)
        hideActivatedLaunchers: true                  // launcher row hidden while its app runs
        taskReorderingEnabled: true                   // information for the future reorder UI (§ 8.4)

        // Grouping: multi-window apps collapse into one row (plan § 9.2).
        groupMode: TaskManager.TasksModel.GroupApplications
        groupInline: false                            // tree groups, no flatten proxy in the chain

        // No filtering in S3: the dock shows pinned + all running apps;
        // desktop/screen/activity filters arrive config-gated in S4.
        filterByScreen: false
        filterByCurrentVirtualDesktop: false
        filterByActivity: false

        // Model → config: the ONLY writer of the persisted pin list
        // (plan § 8.3 / § 8.6; the upstream task manager pattern,
        // applets/taskmanager/qml/main.qml:190-192). The equal-value guard
        // keeps the write event-proportional: the two identical-list cases
        // (startup load-back, in-process config edits) write nothing.
        // writeConfig() additionally forces the value to disk immediately —
        // the same persistence pattern the stock Panel containment uses
        // after writing its own config (containments/panel/
        // LayoutManager.js:91-92) — so persistence is deterministic and
        // crash-safe, not dependent on the shell's periodic flush.
        // launcherListChanged itself fires only on actual list changes
        // (guard: launchertasksmodel.cpp:474-513), so there is no repeated
        // serialization.
        onLauncherListChanged: {
            if (JSON.stringify(Plasmoid.configuration.pinnedLaunchers)
                !== JSON.stringify(launcherList)) {
                Plasmoid.configuration.pinnedLaunchers = launcherList;
                Plasmoid.configuration.writeConfig();
            }
        }

        // Startup choreography (plan § 10.6; the upstream applet's exact
        // order, applets/taskmanager/qml/main.qml:231-238):
        //   1. apply the persisted pin list (config → model),
        //   2. only then attach the view — the Repeater's model is
        //      assigned HERE, never as a declarative binding, so no
        //      delegate can be created before the model holds its initial
        //      configuration (and no build-destroy-build churn happens on
        //      every panel start).
        // Object lifecycle note: all sibling objects of this document are
        // fully constructed before any Component.onCompleted handler
        // runs, so the forward reference to dockRepeater below is safe —
        // the upstream applet does the same.
        Component.onCompleted: {
            launcherList = Plasmoid.configuration.pinnedLaunchers;
            dockRepeater.model = tasksModel;
        }
    }

    // ---- Config → model: external changes (S3.1) ----------------------------
    // In-process configuration changes (a future settings page, scripted
    // config writes picked up on restart) propagate into the model — the
    // upstream pattern (applets/taskmanager/qml/main.qml:357-369).
    // Loop-free by construction: writing the model list back to config
    // fires onPinnedLaunchersChanged, and LauncherTasksModel::
    // setLauncherList() ignores equal values
    // (launchertasksmodel.cpp:474), so the re-assignment is a no-op —
    // the documented upstream reasoning for this exact loop.
    Connections {
        target: Plasmoid.configuration

        function onPinnedLaunchersChanged(): void {
            tasksModel.launcherList = Plasmoid.configuration.pinnedLaunchers;
        }
    }

    // ---- System panel background OFF (S2.4) ------------------------------
    // NoBackground makes the shell Panel.qml use an empty imagePath for
    // every panel-background FrameSvg (verified: views/Panel.qml:155-180),
    // so only the dock's own rounded rectangle is visible.
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground

    // ---- Orientation (S2.6) ------------------------------------------------
    // Single place where orientation-dependent sizing is decided. The
    // dock UI itself stays horizontal; a vertical edge still renders
    // (icons in a column) so nothing breaks if Plasma ever places the
    // containment on a side edge, but no vertical-mode polish is done.
    readonly property bool verticalPanel: Plasmoid.formFactor === PlasmaCore.Types.Vertical

    // ---- Appearance constants (S2.4) --------------------------------------
    // A small, explicit set of constants; user-facing configuration
    // arrives with the S4 design pass.
    readonly property int internalMargin: Math.round(Kirigami.Units.smallSpacing) + 4 // padding inside the dock background
    readonly property int iconSize: 48                    // tile edge upper bound (target icon size; renamed from the S2 placeholder cap in S3.2 per plan § 14/S3.2 — same 48px clamp, S4 makes it config-driven)
    readonly property int placeholderSpacing: Math.round(Kirigami.Units.smallSpacing) // S2.3 tile gap (name kept from S2)
    readonly property color dockBackgroundColor: "#1b1d24" // neutral dark gray
    readonly property int dockBackgroundOpacity: 78       // percent
    readonly property int dockCornerRadius: 16             // px

    // ---- Adaptive tile edge (S2-KIT-V3, user report 2026-12-02) -------------
    // The tile size follows the panel THICKNESS axis instead of being a
    // fixed 48px: whatever thickness Plasma gives the window right now,
    // the tiles fit inside the capsule with internalMargin on both
    // sides, growing toward iconSize when the user makes the
    // panel thicker (e.g. via the S2 kit height=64) and shrinking when
    // it is thinner. Math.max floors the value so a zero-height window
    // during startup cannot produce a negative edge.
    readonly property real tileEdge: {
        var available = (verticalPanel ? root.width : root.height)
                        - 2 * internalMargin;
        return Math.max(8, Math.min(iconSize, available));
    }

    // ---- Sizing (S2.2) ------------------------------------------------------
    // Preferred LENGTH along the panel axis: content + both internal
    // margins. Never derived from the window/screen — no fixed
    // screen-width assumptions, no feedback loop.
    //
    // RUNTIME FIX (S2 post-acceptance, 2026-11-29): fillWidth/fillHeight
    // are now set EXPLICITLY to false. Merely leaving them unset was not
    // enough: views/Panel.qml:293-300 forwards the full screen width into
    // panel.length whenever Layout.fillWidth evaluates truthy, and the
    // stock panel also computes it as an explicit boolean binding
    // (containments/panel/main.qml:29-34). An explicit false keeps the
    // preferred-size path active in every ordering of the Plasma
    // startup/restore sequence.
    //
    // On the thickness axis the containment reports the content that
    // FITS the current window (tileEdge + both margins). The window
    // thickness itself is owned by Plasma — set via the scripting
    // `height` property / [Defaults] config, NOT from QML.
    Layout.fillWidth: false
    Layout.fillHeight: false
    Layout.preferredWidth: verticalPanel
        ? root.tileEdge + 2 * internalMargin // thickness axis; Plasma decides the real window thickness
        : dockRow.implicitWidth + 2 * internalMargin
    Layout.preferredHeight: verticalPanel
        ? dockRow.implicitHeight + 2 * internalMargin
        : root.tileEdge + 2 * internalMargin // content that fits; Plasma decides the window thickness

    // ---- Own background (S2.4) ----------------------------------------------
    // Independent geometry: fills the containment item. The native
    // floating margin (the gap between the window and the screen edge)
    // lives OUTSIDE this item and is managed by Plasma (PanelView
    // floating paddings, 8 px by default).
    Rectangle {
        id: dockBackground

        anchors.fill: parent

        radius: Math.min(root.dockCornerRadius, Math.min(width, height) / 2)
        color: Qt.rgba(root.dockBackgroundColor.r,
                       root.dockBackgroundColor.g,
                       root.dockBackgroundColor.b,
                       root.dockBackgroundOpacity / 100)
        // Subtle outline so the translucent surface reads on any wallpaper.
        border.width: 1
        border.color: Qt.rgba(1, 1, 1, 0.12)
    }

    // ---- Dock content (S2.3 row, S3.1 model, S3.2 delegate) -----------------
    // Real rows, real icons (S3.2): the centered Row is driven by the
    // single TasksModel through the Repeater below — one TaskIcon tile per
    // top-level model row (pinned launcher, running app or group parent;
    // the launcher of a running pinned app is hidden and the app's window
    // or group occupies its pinned slot instead — launchInPlace). The S2
    // geometry chain is untouched: this stays a plain centered Row (NOT a
    // stretchy layout — S2 D3 lesson), the tiles keep the adaptive tileEdge,
    // and the panel length still follows dockRow.implicitWidth — with real
    // icons, opening and closing windows now exercises exactly the S2
    // dynamic-width path (plan § 10.5 rule 4).
    Row {
        id: dockRow

        anchors.centerIn: parent
        spacing: root.placeholderSpacing

        Repeater {
            id: dockRepeater

            // model attached imperatively in tasksModel.Component.onCompleted
            // (AFTER the persisted launcher list is applied — see there).

            // ---- S3.2/S3.3: the real delegate ---------------------------------
            // Model-role extraction happens HERE, at the delegate site: the
            // row's verified roles are read once and passed into TaskIcon as
            // plain properties — the component itself stays free of model
            // and Repeater internals (plan § 10.3). The S2 sizing is
            // untouched: the delegate keeps the adaptive tileEdge, so the
            // row implicit width — and with it the panel length — follows
            // the real task count.
            //
            // S3.3: the interaction is owned HERE too (the delegate, not
            // the leaf): the two TapHandlers below forward this delegate's
            // CURRENT row, its live model data and the click modifiers to
            // the ported upstream dispatcher in TaskTools.js.
            delegate: TaskIcon {
                id: taskDelegate

                required property var model
                required property int index

                width: root.tileEdge
                height: root.tileEdge

                iconSource: model.decoration
                appName: model.AppName || model.display

                isLauncher: model.IsLauncher
                isWindow: model.IsWindow
                isStartup: model.IsStartup
                isActive: model.IsActive
                isMinimized: model.IsMinimized
                isDemandingAttention: model.IsDemandingAttention
                isGroupParent: model.IsGroupParent
                childCount: model.ChildCount

                // ---- S3.3: left-click interaction ----------------------------
                // The exact TapHandler form of the upstream delegate
                // (plasma-desktop Task.qml:420-431): the handler owns
                // nothing — it forwards the delegate's live row, its live
                // model data and the click modifiers to the dispatcher,
                // which resolves every model index synchronously at click
                // time (no cached rows, no stored indexes — the TasksModel
                // re-sorts and re-groups dynamically). Shift+left click is
                // routed inside the dispatcher to the new-instance request,
                // with an early return, so one gesture can never trigger
                // both paths.
                TapHandler {
                    acceptedButtons: Qt.LeftButton
                    onTapped: (eventPoint, button) => {
                        TaskTools.activateTask(taskDelegate.index,
                                                taskDelegate.model,
                                                point.modifiers,
                                                tasksModel);
                    }
                }

                // ---- S3.3: middle-click new instance -------------------------
                // A separate handler, so the two gestures can never trigger
                // each other (upstream Task.qml:433-449; the default
                // middleClickAction is NewInstance — main.xml:109-120).
                TapHandler {
                    acceptedButtons: Qt.MiddleButton
                    onTapped: (eventPoint, button) => {
                        TaskTools.requestNewInstance(taskDelegate.index,
                                                     tasksModel);
                    }
                }

                // ---- S3.4: right-click context menu -------------------------
                // A third, button-separated handler: a right click can
                // never reach the S3.3 left/middle handlers and vice
                // versa (TapHandlers accept only their own buttons). It
                // forwards the delegate's CURRENT row and its live
                // model data to the host's openTaskContextMenu(), which
                // creates the menu lazily from the taskMenuComponent.
                // Startup rows (the transient spinner tile of an
                // application that is already launching) open no menu —
                // the S3.3 startup no-op convention extended to the
                // right button.
                TapHandler {
                    acceptedButtons: Qt.RightButton
                    onTapped: (eventPoint, button) => {
                        root.openTaskContextMenu(taskDelegate,
                                                 taskDelegate.index,
                                                 taskDelegate.model);
                    }
                }
            }
        }

        // ---- Empty-state hint (plan § 10.5, TD-008) --------------------------
        // With zero pins and zero windows the Repeater contributes nothing
        // and the row — and with it the window — would collapse to a
        // near-invisible capsule that is hard to find and grab (edit mode).
        // The plain-text hint keeps a small, discoverable capsule until the
        // first task appears; invisible children take no space in a Row, so
        // the hint never widens a populated dock.
        Text {
            visible: tasksModel.count === 0
            text: i18n("AeroDock is empty — launch an app to see it here")
            color: Kirigami.Theme.textColor
            opacity: 0.65
            font: Kirigami.Theme.smallFont
        }
    }

    // ---- Context menu (S3.4: pin / unpin / reorder) -----------------------
    // Lazy lifecycle (the upstream task manager + P1 pattern, the brief's
    // § 5.1): the Component below instantiates NOTHING until a right click
    // happens; openTaskContextMenu() then creates exactly one menu with
    // createObject(), and the menu destroys itself when its status becomes
    // Closed (TaskContextMenu.qml) — no menu object stays alive between
    // clicks, none is ever instantiated per delegate. Repeated open/close
    // cycles cannot accumulate objects (the destroy-on-Closed guarantee).
    Component {
        id: taskMenuComponent

        TaskContextMenu {
        }
    }

    // Opens the context menu of one dock item (S3.4 launcher
    // management, S3.5 window actions). The delegate passes ITSELF
    // (the menu's visualParent), its CURRENT row and its LIVE model
    // data; the menu receives the item's launcher URLs as plain
    // identity values and — since S3.5 — the application's window
    // snapshot (TaskTools.contextWindowList: the plain per-window
    // records of the right-clicked application, captured at open
    // time; never a row or model index), and decides everything else
    // through the model's native methods — no row or model index is
    // ever stored anywhere (the S3.3 click-time rule;
    // TaskContextMenu.qml re-resolves windows by their transient ids
    // at action time, through the dispatcher's helpers).
    //
    // Startup rows open no menu (see the delegate's right TapHandler), and
    // rows without a launcher URL (windows the model could not map to any
    // application) have nothing to pin, unpin or reorder — no menu either,
    // instead of an empty popup.
    function openTaskContextMenu(delegateItem, row, model): void {
        if (model.IsStartup) {
            return;
        }

        const urlWithoutIcon = model.LauncherUrlWithoutIcon;
        if (!urlWithoutIcon || urlWithoutIcon.toString() === "") {
            return;
        }

        taskMenuComponent.createObject(delegateItem, {
            "visualParent": delegateItem,
            "tasksModel": tasksModel,
            "launcherUrl": model.LauncherUrl,
            "launcherUrlWithoutIcon": urlWithoutIcon,
            "edgeLocation": Plasmoid.location,
            // S3.5: the plain window snapshot of this application (the
            // dispatcher enumerates the group's children — or the single
            // window itself — at open time and returns plain records:
            // transient window id, title, state flags; never indexes).
            "windowSnapshot": TaskTools.contextWindowList(row, model, tasksModel),
        }).openRelative();
    }
}
