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

    Geometry, stage S4.1 — RESPONSIVE geometry (the S4 research
    § 4.2.2 cascade, the S4.1 brief § 5 corrections, equality-proven
    against tests/s4.1/oracle_geometry.py by tests/s4.1/
    ladder-equality.mjs). The accepted S2 adaptive tileEdge stays the
    BASE; the dock content gains the never-overflow dimension through
    one pure function — ladderFit(n, budget, tilePref, margin, spacing)
    — applied at two levels:
      Level 1 (the host): builds the fit-mode request from the
      screen-bound budget, so the request itself can never exceed the
      screen; the empty model requests the D3 text-free capsule
      length instead.
      Level 2 (the delegates): re-runs the same ladder against the
      length the panel window ACTUALLY provides, so Custom/Fill
      lengths divide the window without overflow; while the window is
      not yet usable the host sizes stand (the startup guard — first
      paint identical to S3).
    The ladder is integer-arithmetic, uniform (equal slots, equal
    gaps), and shrinks in a fixed order: preference -> smaller tiles
    (the soft 16 px floor is a SIGNAL only, never a bound) -> tiles at
    the 8 px validity floor with the gap compressed uniformly ->
    degenerate 1 px tiles. A vertical edge uses the SAME cascade with
    transposed axes, rendered by the positioner twin (dockColumn —
    the row becomes a column, plan W7: render-correct, polish D11).

    Surface, stage S4.2 — the Liquid Glass surface (the S4 research
    § 4.3 Option A; component edition 3, 2026-12-25, the compositor
    blur edition: the supplied standalone component is the
    authoritative implementation — it supersedes edition 2, the
    glossy / viscous gradient material, whose translucency without
    real blur read as a nearly opaque plate (the user's reported
    defect; the edition history is documented in S4.2_REPORT.md,
    S4.2_VISUAL_REFINEMENT_REPORT.md and
    GLASS_COMPONENT_INTEGRATION_REPORT.md, the edition-3 integration
    in S4.2_COMPOSITOR_BLUR_REPORT.md). A real panel on Wayland
    cannot see what is under it, so the BLUR IS THE COMPOSITOR'S
    JOB: the host enables KWin blur-behind by giving up the
    NoBackground contract (see the backgroundHints block below —
    the exact PanelView mechanism, verified against
    plasma-workspace), and the integrated component
    contents/ui/GlassSurface.qml declares compositorBlur: true,
    which drops its glass body to the 0.52 translucency meant for
    compositor-blurred content showing through (0.90 without any
    blur path — the honest fallback; the component also offers an
    in-window `backdrop` blur path for hosts that DO own their
    background, not usable by a Wayland panel). The material itself
    is Canvas-painted: three soft ring shadows grown around the
    capsule, the dark glass tint, a soft top light, one broad
    diagonal sheen, a hairline rim gradient (brightest at the
    top-left and bottom-right corners) and a thin inner highlight —
    every layer drawn from the LIVE width/height through paintKey
    (a width/height/property signature that triggers the repaint),
    so the light features track every dock resize. The accepted
    geometry contract is kept: the surface fills the containment,
    the radius is clamped to half the shorter edge (the component's
    effectiveRadius), it owns no input handling, and it is painted
    before the content.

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
      * the background is drawn here (rounded, translucent — since S4.2
        by the layered GlassSurface component) and, since the
        compositor blur edition, the system panel background is
        TRANSLUCENT rather than disabled: Plasmoid.backgroundHints
        is TranslucentBackground, so the shell Panel.qml keeps its
        FrameSvg background visible UNDER the glass and KWin blurs
        what is behind that frame — see the backgroundHints block
        below for the exact verified mechanism;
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

    Sizing model (horizontal panel; S2 + the S4.1 cascade):
        tileEdge       = clamp(thickness - 2*internalMargin, 8, 48)  (S2)
        availLength    = screenLength - 2*edgeSafety          (S4.1)
        hostFit        = ladderFit(n, availLength*, tileEdge, M, S)  (S4.1 L1)
        requestLength  = n*hostFit.tile + (n-1)*hostFit.spacing + 2*M
        emptyLength    = max(2*M + absMinTile, min(emptyEdge, availLength))
        Layout.preferredLength = count === 0 ? emptyLength : requestLength
        effFit         = ladderFit(n, providedLength, hostFit...)   (S4.1 L2)
        delegate width/height = effFit.tile; Row/Column spacing =
        effFit.spacing; tinyMode = effFit.tile < 16 (signal only)
        window thickness = panel.thickness (set by Plasma via the
        scripting `height` property / the [Defaults] config; the QML
        only reports the content height it needs).
        (* with the degenerate-screen clamp, see hostFit below;
         vertical edge: the same cascade with the axes transposed —
         screenGeometry.height, root.height as the provided length,
         Layout.preferredHeight — and the dockColumn positioner.)

    There is no circular dependency (the S4.0 § 4.2.2 argument, kept):
    the level-1 request depends only on n, the thickness and the
    screen geometry — never on root.width/root.height; the ONE host-
    side read of the window's length axis lives in providedLength,
    which nothing in the request chain reads back; delegates receive
    effTile as a plain property and never read parent geometry, the
    row's implicit sizes or their own scale. In fit mode the request
    is honored, so level 2 is idempotent; in Custom/Fill modes the
    provided length governs and the ladder divides it; while the
    window is not yet usable, the host sizes stand (no startup
    flash). Making the panel thicker grows the tiles toward the 48 px
    cap; making it thinner shrinks them instead of clipping; adding
    elements beyond the screen's capacity shrinks the tiles (below
    16 px freely — the floor is a signal), then the uniform gap, and
    the dock never extends past the screen.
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
            // S4.1: the positioner re-parent comes BEFORE the first
            // model attach, so the first generation of delegates lands in
            // the positioner the current edge needs (zero churn) — the
            // same imperative choreography, one step earlier.
            dockRepeater.parent = root.verticalPanel ? dockColumn : dockRow;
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

    // ---- System panel background TRANSLUCENT (S2.4 -> S4.2 compositor
    // blur edition, 2026-12-25) ------------------------------------------
    // S2.4 disabled the system panel background entirely (NoBackground:
    // the shell Panel.qml then uses an empty imagePath for every
    // panel-background FrameSvg, verified: views/Panel.qml). The price,
    // verified in plasma-workspace 6.8.4 (panelview.cpp:1378-1382) and
    // re-verified against master (shell/panelview.cpp, updateMask()):
    // NoBackground makes PanelView call
    // KWindowEffects::enableBlurBehind(this, false) UNCONDITIONALLY —
    // the compositor blur-behind for this window is switched off, and
    // without compositor blur a Wayland panel cannot show what is
    // under it (the window does not see the wallpaper), so any glass
    // material stays nearly opaque. That was the reported S4.2 defect.
    //
    // The fix is the hint itself: with any NON-NoBackground hint,
    // updateMask() instead calls
    // KWindowEffects::enableBlurBehind(this, m_theme.blurBehindEnabled(),
    //                                mask)
    // where the mask is the shell's panelMask — the rounded silhouette
    // of the drawn panel background frame (views/Panel.qml), and the
    // theme gate blurBehindEnabled() defaults to TRUE (libplasma
    // Plasma::Theme: the [BlurBehindEffect] enabled key of the theme's
    // metadata.desktop, default true — Breeze does not disable it).
    // TranslucentBackground is the semantically exact choice: the
    // shell draws its translucent `widgets/panel-background` FrameSvg
    // under the dock (its tint now part of the stack, theme-dependent)
    // and KWin blurs everything behind that frame. The GlassSurface
    // component paints our glass material ON TOP of that layer and,
    // told compositorBlur: true, drops to the 0.52 translucency meant
    // for blurred content showing through.
    //
    // Trade-offs, accepted with the edition (the report documents
    // them): the stock background frame is visible under the glass
    // (same rounded silhouette; a strongly-opaque theme panel
    // background would mute the blur — judge on the kit's V7 row),
    // and the blur region is the STOCK frame's silhouette, not the
    // component's own radius — the two are visually coextensive while
    // the radii stay close. Panel opacity mode (stock setting,
    // default Adaptive) still governs when the translucent variant
    // is drawn: in Opaque mode the solid svg covers the blur.
    Plasmoid.backgroundHints: PlasmaCore.Types.TranslucentBackground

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
    // S4.1 rename (2026-12-18): the S2 placeholder name for the tile
    // gap is retired — the gap stopped being a fixed placeholder value
    // in S4.1 (it now compresses uniformly at extreme element counts),
    // so the stale name had to go. Same base value and semantics as
    // S2/S3.
    readonly property int tileSpacing: Math.round(Kirigami.Units.smallSpacing) // base tile gap (the S2.3 value; the S4.1 ladder compresses it uniformly only when needed)
    // ---- S4.1 responsive-geometry constants (research § 4.2.2 + the
    // S4.1 brief; oracle_geometry.py candidates, equality-pinned by
    // tests/s4.1/ladder-equality.mjs — absMinTile/spacingFloor must
    // match the oracle's ABS_MIN/SPACING_FLOOR exactly) ---------------
    // absMinTile is the VALIDITY floor (it matches the lower clamp of
    // the S2 tileEdge itself), not a comfort floor; spacingFloor is
    // the uniform-compression floor of the tile gap. The D2 16 px
    // floor is deliberately NOT a constant here: it is a SIGNAL only
    // (tinyMode below) and never appears in any size binding.
    readonly property int absMinTile: 8     // validity floor (the S2 clamp's own floor)
    readonly property int spacingFloor: 2   // uniform tile-gap compression floor
    readonly property int edgeSafety: 24     // screen-edge safety margin, per side (candidate)
    readonly property int emptyEdge: 128     // D3: empty-capsule length (~8 gridUnit; tuning candidate)
    // S4.2 (2026-12-23; component editions 2-3): the S2.4
    // background constants (dockBackgroundColor, dockBackgroundOpacity,
    // dockCornerRadius) moved into GlassSurface.qml — the surface's
    // radius/opacity/rim/reflection/shadow tuning lives at the ONE
    // tuning point the plan § S4.2 prescribes (the component's named
    // properties). The accepted S2 radius CLAMP is unchanged (the
    // component's effectiveRadius caps the requested radius at half
    // the shorter edge; the supplied compositor-blur edition's
    // default radius is 24 — see GlassSurface.qml).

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

    // ---- The responsive ladder (S4.1, equality-proven against the oracle) ---
    // THE one pure function of the stage: fits n equal tiles and
    // (n-1) uniform gaps plus both margins into `budget`, shrinking in
    // the fixed order  preference -> tiles (soft 16 px: a signal
    // only) -> tiles at the validity floor with the gap compressed
    // -> degenerate 1 px tiles. Returns { tile, spacing }, or null
    // when even 1-px tiles cannot fit (the callers keep the host
    // sizes — the startup guard). tests/s4.1/ladder-equality.mjs
    // extracts THIS EXACT TEXT and runs it against 500 oracle cases:
    // keep it free of braces in comments and of every root-scope
    // reference (only n, budget, tilePref, margin, spacing and the
    // two constants absMinTile/spacingFloor may appear).
    function ladderFit(n, budget, tilePref, margin, spacing) {
        var inner = budget - 2 * margin;
        if (inner < n) {
            return null;   // not even 1-px tiles fit: the caller keeps the host sizes
        }
        if (n * tilePref + (n - 1) * spacing <= inner) {
            return { tile: tilePref, spacing: spacing };
        }
        if (n * absMinTile + (n - 1) * spacing <= inner) {
            return { tile: Math.min(tilePref,
                                    Math.floor((inner - (n - 1) * spacing) / n)),
                     spacing: spacing };
        }
        if (n * absMinTile + (n - 1) * spacingFloor <= inner) {
            return { tile: absMinTile,
                     spacing: Math.min(spacing,
                                       Math.floor((inner - n * absMinTile) / (n - 1))) };
        }
        var degenerateGap = (n > 1)
            ? Math.max(0, Math.min(spacingFloor,
                                   Math.floor((inner - n) / (n - 1))))
            : 0;
        return { tile: Math.max(1, Math.floor((inner - (n - 1) * degenerateGap) / n)),
                 spacing: degenerateGap };
    }

    // ---- Available screen length, axis-transposed (S4.1) ------------------
    // The Plasma-owned screen extent along the dock's LENGTH axis
    // minus the per-side edge safety — the independent bound of the
    // level-1 request. Purely external input, event-driven through
    // Plasmoid.screenGeometry; an unknown geometry (empty rect) is
    // reported as 0 and handled by the host-side degenerate clamp
    // below, so the request stays well-formed at every startup phase.
    readonly property real availLength: {
        var geom = Plasmoid.screenGeometry;
        var length = 0;
        if (geom) {
            length = verticalPanel ? geom.height : geom.width;
        }
        return (length > 2 * edgeSafety) ? (length - 2 * edgeSafety) : 0;
    }

    // ---- S4.1 Level 1: the fit-mode request (host side) --------------------
    // hostFit sizes the request for the n CURRENT elements against the
    // screen-bound budget; the degenerate-screen clamp (the oracle's
    // documented P9 exception) keeps the request well-formed even on
    // an unknown/degenerate screen, where the ladder's guard then
    // yields the minimal 1-px fit. The request therefore never
    // exceeds the screen on any real screen.
    readonly property var hostFit: {
        var n = Math.max(1, tasksModel.count);
        var avail = availLength;
        if (avail < 2 * internalMargin + n) {
            avail = 2 * internalMargin + n;   // degenerate-screen clamp (P9 note)
        }
        return ladderFit(n, avail, tileEdge,
                         internalMargin, tileSpacing);
    }

    // The preferred LENGTH the containment reports to the shell for a
    // populated dock: n tiles + gaps + both margins — content-driven
    // through the ladder (the S2 request channel, kept; the literal
    // implicitWidth binding is superseded by the supervised change the
    // research § 4.2.2 prescribes).
    readonly property int requestLength: {
        var n = Math.max(1, tasksModel.count);
        return n * hostFit.tile + (n - 1) * hostFit.spacing
               + 2 * internalMargin;
    }

    // The empty-capsule length (S4.1 § 6, decision D3): at most
    // emptyEdge (128 px candidate), never above the available length,
    // never below one minimal tile plus both margins (the oracle's
    // E1/E2 properties).
    readonly property int emptyLength:
        Math.max(2 * internalMargin + absMinTile,
                 Math.min(emptyEdge, availLength))

    // ---- S4.1 Level 2: adapt to the length Plasma provides ---------------
    // The length the panel window ACTUALLY provides along the dock's
    // length axis (in fit mode it follows the request; in Custom/Fill
    // modes it is the user's/native setting). This is the ONE
    // host-side read of the window's length axis — nothing in the
    // request chain reads it back, so no binding loop is possible.
    readonly property real providedLength:
        verticalPanel ? root.height : root.width

    // effFit re-runs the ladder against the provided length, with the
    // host sizes as the preference. null (the window not yet usable:
    // startup, a pathologically short custom window) keeps the host
    // sizes — the startup guard; the first paint is identical to S3.
    readonly property var effFit: {
        var n = Math.max(1, tasksModel.count);
        var fit = ladderFit(n, providedLength, hostFit.tile,
                            internalMargin, hostFit.spacing);
        return (fit === null) ? hostFit : fit;
    }

    // The uniform slot every delegate takes, and the uniform gap the
    // positioner takes (equal-width slots by construction — one
    // value for all elements).
    readonly property real effTile: effFit.tile
    readonly property real effSpacing: effFit.spacing

    // D2: the soft 16 px floor is a SIGNAL ONLY (for the S4.2/S4.3
    // visual pass) — it never appears in any size binding and never
    // blocks shrinking.
    readonly property bool tinyMode: effTile < 16

    // ---- Sizing (S2.2 + the S4.1 supervised change) -------------------------
    // Preferred LENGTH along the panel axis. S4.1 replaces the raw
    // implicitWidth report with the computed ladder request (the
    // supervised change the research § 4.2.2 prescribes): requestLength
    // for a populated dock, emptyLength (the D3 capsule) for the empty
    // model. Still never derived from the window/screen length — the
    // request chain reads only n, the thickness and the screen
    // geometry, so there is no feedback loop.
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
        : (tasksModel.count === 0
           ? root.emptyLength
           : root.requestLength)
    Layout.preferredHeight: verticalPanel
        ? (tasksModel.count === 0
           ? root.emptyLength
           : root.requestLength)
        : root.tileEdge + 2 * internalMargin // content that fits; Plasma decides the window thickness

    // ---- Own background (S2.4 -> S4.2: the Liquid Glass surface) ----------
    // Independent geometry: fills the containment item. The native
    // floating margin (the gap between the window and the screen edge)
    // lives OUTSIDE this item and is managed by Plasma (PanelView
    // floating paddings, 8 px by default) — the surface's own soft
    // ring shadows paint into that transparent ring of window space
    // (nothing in the shell's Panel.qml clips them; see
    // GlassSurface.qml).
    // S4.2 (component edition 3, 2026-12-25 — the compositor blur
    // edition): the surface is the supplied standalone GlassSurface
    // component (a QtQuick leaf; the host owns geometry and
    // stacking), painting the dark frosted-glass material — ring
    // shadows, tint, top light, one diagonal sheen, a hairline rim —
    // from the live size through its paintKey. The instance declares
    // the compositor path: with backgroundHints now TranslucentBackground
    // (see the block above), KWin blurs behind the stock translucent
    // frame UNDER this glass, and compositorBlur: true selects the
    // 0.52 glass translucency meant for that blurred content. The
    // component's OTHER blur path (the in-window `backdrop` grab) is
    // deliberately NOT used here: a Wayland panel cannot see the
    // wallpaper, so there is no in-window backdrop to blur — no
    // `backdrop` is ever set. No tuning property is overridden: the
    // component defaults ARE the stage set. The geometry contract
    // did NOT change: anchors.fill of the containment, the radius
    // clamp at half the shorter edge, no input handling, painted
    // before the dock content below.
    GlassSurface {
        id: dockBackground

        anchors.fill: parent

        // S4.2 compositor blur edition: the host has KWin blur-behind
        // enabled (the TranslucentBackground hint above), so the glass
        // runs at the translucency meant for compositor-blurred
        // content showing through (0.52; without this flag the
        // component falls back to the nearly-opaque 0.90 material —
        // the reported defect).
        compositorBlur: true
    }

    // ---- Dock content (S2.3 row, S3.1 model, S3.2 delegate) -----------------
    // Real rows, real icons (S3.2): the centered positioner is driven by
    // the single TasksModel through the one Repeater below — one TaskIcon
    // tile per top-level model row (pinned launcher, running app or group
    // parent; the launcher of a running pinned app is hidden and the app's
    // window or group occupies its pinned slot instead — launchInPlace).
    // The positioner stays a PLAIN centered Row (NOT a stretchy layout —
    // the S2 D3 lesson); the S4.1 sizing rides the delegate (effTile) and
    // the positioner gap (effSpacing), while the panel length request is
    // computed host-side (requestLength — the supervised change of the
    // research § 4.2.2), so opening and closing windows still exercises
    // the dynamic-width path (plan § 10.5 rule 4) with the
    // fit-to-screen dimension on top.
    Row {
        id: dockRow

        visible: !root.verticalPanel
        anchors.centerIn: parent
        spacing: root.effSpacing

        // S4.1: the one dockRepeater is re-parented INTO this positioner
        // (or into dockColumn below) by the orientation choreography —
        // deliberately NOT nested declaratively: the S3.1 imperative
        // attach order (launcher list first, then the model) stays the
        // single place where the view is wired.
    }

    // ---- Vertical twin (S4.1, plan W7: the row becomes a column) ---------
    // The axis-transposed positioner: a plain Column (NOT a
    // ColumnLayout — the S2 D3 lesson applies to both axes), rendering
    // the SAME delegate chain with upright icons. Render-correct is the
    // stage goal; the visual polish is deliberately deferred to D11/
    // S4.3, exactly as the plan's W7 wording prescribes.
    Column {
        id: dockColumn

        visible: root.verticalPanel
        anchors.centerIn: parent
        spacing: root.effSpacing
    }

    // ---- S4.1 orientation choreography (the rare edge move) ---------------
    // When the containment changes formFactor axis (the user drags the
    // panel to a side edge or back), the ONE dockRepeater moves into
    // the positioner the new orientation needs and the model is
    // re-attached, regenerating the delegates into it — the S3.1
    // imperative churn-control style. Everything stays event-driven:
    // this fires only on the actual orientation change, never on
    // resize. During component construction (a binding-initialized
    // verticalPanel on a side-edge startup) the Repeater may not exist
    // yet — the startup re-parent is owned by the model's
    // Component.onCompleted instead, so the guard simply waits.
    onVerticalPanelChanged: {
        if (dockRepeater === null) {
            return;
        }
        dockRepeater.parent = verticalPanel ? dockColumn : dockRow;
        dockRepeater.model = null;
        dockRepeater.model = tasksModel;
    }

    // ---- THE one Repeater (S3.1 model + S4.1 re-parent) -------------------
    Repeater {
        id: dockRepeater

        // model attached imperatively in tasksModel.Component.onCompleted
        // (AFTER the persisted launcher list is applied AND after the
        // positioner re-parent — see there). The S4.1 orientation
        // choreography (root.onVerticalPanelChanged below) re-parents
        // this Repeater between dockRow and dockColumn and re-attaches
        // the model, regenerating the delegates into the new positioner —
        // the S3.1 imperative churn-control style, triggered only by
        // the rare user action of moving a panel between horizontal
        // and vertical edges; a startup in either orientation re-parents
        // BEFORE the first model attach, so the first generation of
        // delegates lands in the right positioner with zero churn.

        // ---- S3.2/S3.3: the real delegate ---------------------------------
        // Model-role extraction happens HERE, at the delegate site: the
        // row's verified roles are read once and passed into TaskIcon as
        // plain properties — the component itself stays free of model
        // and Repeater internals (plan § 10.3). S4.1 sizing: the delegate
        // takes the responsive effTile — the level-2 ladder output, one
        // uniform value for every element (equal-width slots by
        // construction); it never reads parent geometry, the positioner's
        // implicit sizes or its own scale.
        //
        // S3.3: the interaction is owned HERE too (the delegate, not
        // the leaf): the two TapHandlers below forward this delegate's
        // CURRENT row, its live model data and the click modifiers to
        // the ported upstream dispatcher in TaskTools.js.
        delegate: TaskIcon {
            id: taskDelegate

            required property var model
            required property int index

            width: root.effTile
            height: root.effTile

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
