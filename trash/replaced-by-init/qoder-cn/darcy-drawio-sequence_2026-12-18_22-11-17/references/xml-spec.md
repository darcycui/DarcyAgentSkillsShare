# Native draw.io Sequence XML Spec

Source of truth: `/home/darcy/文档/DrawIO/test-sequence.drawio` (page
`客户端初始化时序图`). The example is copied to `assets/test-sequence.drawio`.
All styles below are the **child `mxCell` styles** actually used by draw.io; the
`mermaidBaseStyle` attributes in the example are metadata from the original
Mermaid conversion and are not the rendered style.

## 1. File and XML structure

```xml
<mxfile host="Electron">
  <diagram id="..." name="客户端初始化时序图">
    <mxGraphModel dx="3248" dy="2067" grid="0" gridSize="10" guides="1"
                  tooltips="1" connect="1" arrows="1" fold="0" page="0"
                  pageScale="1" pageWidth="827" pageHeight="1169"
                  math="0" shadow="0" background="#ffffff">
      <root>
        <mxCell id="0" />
        <mxCell id="1" parent="0" />
        <!-- participants, activations, layer-1 edges, frame children, notes -->
      </root>
    </mxGraphModel>
  </diagram>
</mxfile>
```

Rules:

- `mxCell id="0"` is the root layer; `mxCell id="1" parent="0"` is the default layer.
- Participants are `UserObject` wrappers with `label` and `id`; the wrapped
  `mxCell` has **no `id`** and `parent="1"`. Use the `UserObject` id for
  `parent`, `source`, and `target` references.
- Activation cells are child cells with `parent="<participant UserObject id>"`;
  in the example they are serialized as root-level `mxCell` siblings, not
  nested inside the `UserObject` markup.
- Messages, self-message labels, number circles, notes, and frame condition
  labels/divider are on layer `1` (`parent="1"`). Frame children use
  `parent="<frame UserObject id>"`.
- Every edge has `<mxGeometry relative="1" as="geometry">` with source/target
  points; a self-message also has an `<Array as="points">`.
- Unique ids; no XML comments; escape `&quot;` inside style JSON, `&lt;br&gt;`
  for line breaks in labels, and `&amp;` in text.
- `page="0"` hides page breaks; the canvas can be much larger than
  `pageWidth`/`pageHeight`.
- `background="#ffffff"` on `mxGraphModel` gives the exports a white
  background; without it the SVG stays transparent.

## 2. Participant styles

### 2.1 Actor (stick figure + lifeline)

Label: `调用方`. Geometry: `x` omitted (0), `y` omitted (0), `width="150"`,
`height="1975"`.

```text
html=1;shape=umlLifeline;perimeter=lifelinePerimeter;whiteSpace=wrap;container=1;dropTarget=0;collapsible=0;recursiveResize=0;outlineConnect=0;portConstraint=eastwest;newEdgeStyle={"edgeStyle":"sequenceEdgeStyle","libavoidRouting":0,"curved":0,"rounded":0};lifelineDashed=0;strokeWidth=2;rounded=1;absoluteArcSize=1;arcSize=6;lifelineColor=light-dark(#9370DB,#cccccc);participant=seqActorStick;verticalAlign=bottom;align=center;spacingBottom=4;size=90;lifelineMirror=1;fillColor=#ffe6cc;strokeColor=#d79b00;fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;
```

```xml
<UserObject label="调用方" id="p_actor">
  <mxCell parent="1" style="html=1;shape=umlLifeline;perimeter=lifelinePerimeter;whiteSpace=wrap;container=1;dropTarget=0;collapsible=0;recursiveResize=0;outlineConnect=0;portConstraint=eastwest;newEdgeStyle={&quot;edgeStyle&quot;:&quot;sequenceEdgeStyle&quot;,&quot;libavoidRouting&quot;:0,&quot;curved&quot;:0,&quot;rounded&quot;:0};lifelineDashed=0;strokeWidth=2;rounded=1;absoluteArcSize=1;arcSize=6;lifelineColor=light-dark(#9370DB,#cccccc);participant=seqActorStick;verticalAlign=bottom;align=center;spacingBottom=4;size=90;lifelineMirror=1;fillColor=#ffe6cc;strokeColor=#d79b00;fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" vertex="1">
    <mxGeometry height="1975" width="150" as="geometry" />
  </mxCell>
</UserObject>
```

### 2.2 Object (rounded header + lifeline)

Geometry: `y` omitted (0), height `1950`; width = text width + 20 px
(10 px left + 10 px right). The example widths are tuned, not derived from a
fixed constant.

```text
html=1;shape=umlLifeline;perimeter=lifelinePerimeter;whiteSpace=wrap;container=1;dropTarget=0;collapsible=0;recursiveResize=0;outlineConnect=0;portConstraint=eastwest;newEdgeStyle={"edgeStyle":"sequenceEdgeStyle","libavoidRouting":0,"curved":0,"rounded":0};lifelineDashed=0;strokeWidth=2;rounded=1;absoluteArcSize=1;arcSize=6;lifelineColor=light-dark(#9370DB,#cccccc);size=65;lifelineMirror=1;fillColor=#f5f5f5;strokeColor=#666666;fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;fontColor=#333333;
```

```xml
<UserObject label="CarCCenterManager" id="p_mgr">
  <mxCell parent="1" style="html=1;shape=umlLifeline;perimeter=lifelinePerimeter;whiteSpace=wrap;container=1;dropTarget=0;collapsible=0;recursiveResize=0;outlineConnect=0;portConstraint=eastwest;newEdgeStyle={&quot;edgeStyle&quot;:&quot;sequenceEdgeStyle&quot;,&quot;libavoidRouting&quot;:0,&quot;curved&quot;:0,&quot;rounded&quot;:0};lifelineDashed=0;strokeWidth=2;rounded=1;absoluteArcSize=1;arcSize=6;lifelineColor=light-dark(#9370DB,#cccccc);size=65;lifelineMirror=1;fillColor=#f5f5f5;strokeColor=#666666;fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;fontColor=#333333;" vertex="1">
    <mxGeometry height="1950" width="167" x="560" as="geometry" />
  </mxCell>
</UserObject>
```

- `size=65` is the object header height; `size=90` is the actor header height.
- `lifelineMirror=1` makes the lifeline extend downward from the header. In the
  current draw.io version it also renders a mirrored participant header at the
  bottom of the lifeline; the example includes it. Keep it to match the example,
  or change it only when the user explicitly wants a single top header.
- `lifelineDashed=0` keeps the lifeline solid; the example lifeline color is
  purple (`#9370DB` light / `#cccccc` dark).
- `strokeColor=default` and `gradientColor=none` appear as harmless variants in
  the example; normalize object headers to `strokeColor=#666666` and omit
  `gradientColor`.

## 3. Activation (control focus)

Style:

```text
html=1;points=[];perimeter=orthogonalPerimeter;outlineConnect=0;targetShapes=umlLifeline;portConstraint=eastwest;newEdgeStyle={"edgeStyle":"sequenceEdgeStyle","libavoidRouting":0,"curved":0,"rounded":0};fillColor=#fff2cc;strokeColor=#d6b656;fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;
```

```xml
<UserObject label="CarCCenterManager" id="p_mgr">
  <mxCell parent="1" style="html=1;shape=umlLifeline;perimeter=lifelinePerimeter;whiteSpace=wrap;container=1;dropTarget=0;collapsible=0;recursiveResize=0;outlineConnect=0;portConstraint=eastwest;newEdgeStyle={&quot;edgeStyle&quot;:&quot;sequenceEdgeStyle&quot;,&quot;libavoidRouting&quot;:0,&quot;curved&quot;:0,&quot;rounded&quot;:0};lifelineDashed=0;strokeWidth=2;rounded=1;absoluteArcSize=1;arcSize=6;lifelineColor=light-dark(#9370DB,#cccccc);size=65;lifelineMirror=1;fillColor=#f5f5f5;strokeColor=#666666;fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;fontColor=#333333;" vertex="1">
    <mxGeometry height="1950" width="167" x="560" as="geometry" />
  </mxCell>
</UserObject>
<mxCell id="p_mgr_act1" parent="p_mgr" style="html=1;points=[];perimeter=orthogonalPerimeter;outlineConnect=0;targetShapes=umlLifeline;portConstraint=eastwest;newEdgeStyle={&quot;edgeStyle&quot;:&quot;sequenceEdgeStyle&quot;,&quot;libavoidRouting&quot;:0,&quot;curved&quot;:0,&quot;rounded&quot;:0};fillColor=#fff2cc;strokeColor=#d6b656;fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" vertex="1">
  <mxGeometry x="79" y="111" width="10" height="138" as="geometry" />
</mxCell>
```

The activation is a root-level `mxCell` with `parent="p_mgr"`; it is not nested
inside the `UserObject` markup. The participant's own child `mxCell` (the
lifeline) still has no id.

Geometry:

- Width is always `10`; height spans the active period.
- `x = round(participant.width / 2 - 5)` relative to the participant. For a
  167-wide object this is `79`; for a 150-wide object it is `70`.
- `y` is the absolute-looking timeline coordinate inside the participant
  container (the participant itself starts at `y=0`).
- `activation_abs_left = participant.x + activation.x`;
  `activation_abs_right = activation_abs_left + 10`.
- Messages attach to the activation cell id when the participant is active;
  otherwise they attach to the participant UserObject id.
- The activation is the left side of a self-message loop; do not move it to the
  right of the loop.

Red variant (only when requested): replace the fill/stroke with
`fillColor=#b85450;strokeColor=#b85450;`. The current example uses
`#fff2cc` / `#d6b656`.

## 4. Messages

### 4.1 Normal call message

Style:

```text
endArrow=block;endSize=9;verticalAlign=bottom;spacingBottom=2;edgeStyle=sequenceEdgeStyle;libavoidRouting=0;curved=0;rounded=0;fontSize=16;labelBackgroundColor=none;strokeWidth=1.5;strokeColor=light-dark(#333333,#cccccc);fontColor=light-dark(#333333,#cccccc);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;
```

```xml
<UserObject label="getInstance()" id="msg1">
  <mxCell edge="1" parent="1" source="p_actor" target="p_mgr_act1" style="endArrow=block;endSize=9;verticalAlign=bottom;spacingBottom=2;edgeStyle=sequenceEdgeStyle;libavoidRouting=0;curved=0;rounded=0;fontSize=16;labelBackgroundColor=none;strokeWidth=1.5;strokeColor=light-dark(#333333,#cccccc);fontColor=light-dark(#333333,#cccccc);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;">
    <mxGeometry relative="1" as="geometry">
      <Array as="points">
        <mxPoint x="357" y="111" />
      </Array>
      <mxPoint x="75" y="111" as="sourcePoint" />
      <mxPoint x="639" y="111" as="targetPoint" />
    </mxGeometry>
  </mxCell>
</UserObject>
```

- Label lives on the `UserObject` (`label="getInstance()"`), not on the child
  `mxCell`; `labelBackgroundColor=none` keeps the line visible behind the text.
- Add one midpoint `Array` point at the label anchor. It keeps the label stable
  and makes the edge render as a straight line.
- Endpoints: when the sender/receiver is active, use the facing edge of its
  activation; otherwise use the participant's lifeline center.
  - left-to-right: `source = sender_act_right`, `target = receiver_act_left`.
  - right-to-left: `source = sender_act_left`, `target = receiver_act_right`.
- The label is above the line (`verticalAlign=bottom;spacingBottom=2`).

### 4.2 Dashed return message

Add this prefix to the normal style:

```text
dashed=1;fixDash=1;dashPattern=3 3;
```

```text
dashed=1;fixDash=1;dashPattern=3 3;endArrow=block;endSize=9;verticalAlign=bottom;spacingBottom=2;edgeStyle=sequenceEdgeStyle;libavoidRouting=0;curved=0;rounded=0;fontSize=16;labelBackgroundColor=none;strokeWidth=1.5;strokeColor=light-dark(#333333,#cccccc);fontColor=light-dark(#333333,#cccccc);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;
```

Use it for returns and system callbacks. Keep the arrowhead: the example uses
`endArrow=block;endSize=9` for dashed returns as well.

### 4.3 Self-message (half-open rectangle to the right)

Style:

```text
edgeStyle=none;curved=0;rounded=0;html=1;endArrow=block;endFill=1;endSize=9;verticalAlign=bottom;align=left;fontSize=16;labelBackgroundColor=none;strokeWidth=1.5;strokeColor=light-dark(#333333,#cccccc);fontColor=light-dark(#333333,#cccccc);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;
```

```xml
<UserObject label="" id="self1">
  <mxCell edge="1" parent="1" source="p_mgr_act1" target="p_mgr_act1" style="edgeStyle=none;curved=0;rounded=0;html=1;endArrow=block;endFill=1;endSize=9;verticalAlign=bottom;align=left;fontSize=16;labelBackgroundColor=none;strokeWidth=1.5;strokeColor=light-dark(#333333,#cccccc);fontColor=light-dark(#333333,#cccccc);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;">
    <mxGeometry relative="1" as="geometry">
      <Array as="points">
        <mxPoint x="790" y="388" />
        <mxPoint x="790" y="412" />
      </Array>
      <mxPoint x="649" y="388" as="sourcePoint" />
      <mxPoint x="649" y="412" as="targetPoint" />
    </mxGeometry>
  </mxCell>
</UserObject>
```

Path: `(act_right, y1)` → `(act_right + 141, y1)` → `(act_right + 141, y2)` →
`(act_right, y2)`. The activation bar forms the left side of the half-open
rectangle; the solid arrowhead at the bottom points left into the activation.
Do not use `edgeStyle=orthogonalEdgeStyle` and do not start the loop inside the
activation bar.

Label (separate text cell, not the edge label):

```text
text;html=1;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;fontColor=light-dark(#333333,#cccccc);
```

```xml
<mxCell id="self1_label" parent="1" value="init()" style="text;html=1;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;fontColor=light-dark(#333333,#cccccc);" vertex="1">
  <mxGeometry x="657" y="362" width="290" height="18" as="geometry" />
</mxCell>
```

- `label_x = act_right + 8`; `label_width = 290`; `align=left`.
- `label_y = y1 - label_height - 8`; one line is 18 px tall (y1 − 26), two
  lines are 36 px tall (y1 − 44).
- Long labels use `&lt;br&gt;`, e.g.
  `notifyListeners()&lt;br&gt;遍历 mBinderListenerSet`.
- Number circle goes to the left of the activation:
  `x = act_left - 27`, `y = y1 - 10`, 20 × 20.

## 5. Sequence-number circles

Style:

```text
ellipse;aspect=fixed;fillColor=light-dark(#333333,#cccccc);align=center;verticalAlign=middle;fontColor=light-dark(#FFFFFF,#333333);fontSize=12;
```

```xml
<mxCell id="msg1_num" parent="1" value="1" style="ellipse;aspect=fixed;fillColor=light-dark(#333333,#cccccc);align=center;verticalAlign=middle;fontColor=light-dark(#FFFFFF,#333333);fontSize=12;" vertex="1">
  <mxGeometry x="65" y="101" width="20" height="20" as="geometry" />
</mxCell>
```

Placement:

- Normal message: circle centered on the sender's lifeline/activation at the
  message y. `x = sender_center - 10`, `y = message_y - 10`.
- Self-message: circle left of the activation, `x = act_left - 27`,
  `y = y1 - 10`.
- Values are the message sequence numbers (`1`, `2`, …), stored in `value`,
  not in a `UserObject` label.

## 6. Alt combined fragment

Frame style:

```text
html=1;shape=umlFrame;dashed=1;fixDash=1;dashPattern=2 2;strokeWidth=2;pointerEvents=0;dropTarget=0;fillColor=light-dark(#ECECFF,#1f2020);strokeColor=light-dark(#9370DB,#cccccc);fontSize=16;align=center;verticalAlign=middle;fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);height=20;width=50;
```

```xml
<UserObject label="alt" id="frag1">
  <mxCell parent="1" style="html=1;shape=umlFrame;dashed=1;fixDash=1;dashPattern=2 2;strokeWidth=2;pointerEvents=0;dropTarget=0;fillColor=light-dark(#ECECFF,#1f2020);strokeColor=light-dark(#9370DB,#cccccc);fontSize=16;align=center;verticalAlign=middle;fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);height=20;width=50;" vertex="1">
    <mxGeometry x="491" y="689" width="1513" height="1176" as="geometry" />
  </mxCell>
</UserObject>
<mxCell id="frag1_cond1" parent="frag1" value="[连接成功]" style="text;strokeColor=none;fillColor=none;align=center;verticalAlign=middle;whiteSpace=wrap;fontSize=16;fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);" vertex="1">
  <mxGeometry x="54" y="2" width="1459" height="16" as="geometry" />
</mxCell>
<mxCell id="frag1_divider" parent="frag1" style="shape=line;dashed=1;fixDash=1;dashPattern=2 2;strokeColor=light-dark(#9370DB,#cccccc);" vertex="1">
  <mxGeometry y="724" width="1513" height="1" as="geometry" />
</mxCell>
<mxCell id="frag1_cond2" parent="frag1" value="[连接断开]" style="text;strokeColor=none;fillColor=none;align=center;verticalAlign=middle;whiteSpace=wrap;fontSize=16;fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontColor=light-dark(#333333,#cccccc);" vertex="1">
  <mxGeometry y="726" width="1513" height="16" as="geometry" />
</mxCell>
```

Rules:

- The frame label (`alt`) is on the `UserObject`; the child `mxCell` has no
  value.
- `height=20;width=50` are the tab dimensions, not the frame size.
- `pointerEvents=0;dropTarget=0` prevents the frame from intercepting edges.
- Condition labels and the divider are **children of the frame id**
  (`parent="frag1"`), not nested inside the frame `UserObject` markup.
- First condition label leaves room for the tab: example `x=54`, width
  `frame_width - 54`; the second condition uses full width.
- Divider is a `shape=line` with the same dashed pattern as the frame.
- Frame geometry should cover the branch content. The example spans
  `x=491..2004`, `y=689..1865`; the first branch is above the divider
  (absolute divider y = 689 + 724 = 1413), the second below.
- Do not replace this with a plain rectangle plus a polygon tab; `umlFrame`
  renders the tab and border correctly.

## 7. Notes (optional)

The request that produced this skill did not require notes, but the example
contains four callouts. They are **plain rectangles**, not `shape=note`, on
layer `1`.

Blue note style:

```text
html=1;fillColor=#dae8fc;strokeColor=#6c8ebf;fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;
```

Yellow note style (final callout):

```text
html=1;fillColor=light-dark(#fff5ad,#2a2a2a);strokeColor=light-dark(#aaaa33,#cccccc);fontColor=light-dark(#333333,#cccccc);fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;
```

```xml
<UserObject label="保存业务监听，类型为 Lua 脚本" id="note1">
  <mxCell parent="1" style="html=1;fillColor=#dae8fc;strokeColor=#6c8ebf;fontFamily=Trebuchet MS,Verdana,Arial,sans-serif;fontSize=16;" vertex="1">
    <mxGeometry x="530" y="305" width="228" height="37" as="geometry" />
  </mxCell>
</UserObject>
```

## 8. Current example inventory

### 8.1 Participants

| Label | Kind | x | width | height | header `size` | center | act left / right |
|---|---|---:|---:|---:|---:|---:|---:|
| 调用方 | Actor | 0 | 150 | 1975 | 90 | 75 | — |
| CarCCenterManager | Object | 560 | 167 | 1950 | 65 | 643.5 | 639 / 649 |
| CarCCenterManagerHolder | Object | 848 | 214 | 1950 | 65 | 955 | 950 / 960 |
| Context(系统) | Object | 1151 | 150 | 1950 | 65 | 1226 | 1221 / 1231 |
| ServiceConnection | Object | 1419 | 152 | 1950 | 65 | 1495 | 1490 / 1500 |
| CCenterServiceImpl(ICarCCenter) | Object | 1614 | 260 | 1950 | 65 | 1744 | 1739 / 1749 |
| ICarCCenterListener | Object | 1911 | 165 | 1950 | 65 | 1993.5 | 1989 / 1999 |

### 8.2 Activations

| Participant | id | x (relative) | y | height |
|---|---|---:|---:|---:|
| CarCCenterManager | 14 | 79 | 111 | 138 |
| CarCCenterManager | 22 | 79 | 295 | 1560 |
| CarCCenterManagerHolder | 13 | 102 | 157 | 46 |
| Context(系统) | 15 | 70 | 540 | 93 |
| Context(系统) | 19 | 70 | 1351 | 138 |
| ServiceConnection | 16 | 71 | 633 | 46 |
| ServiceConnection | 20 | 71 | 1489 | 46 |
| CCenterServiceImpl(ICarCCenter) | 17 | 125 | 922 | 185 |
| ICarCCenterListener | 18 | 78 | 1305 | 46 |
| ICarCCenterListener | 21 | 78 | 1809 | 46 |

### 8.3 Messages

`solid` = normal call; `dashed` = return/callback; `self` = self-message.

| # | Label | Type | Endpoint | y |
|---:|---|---|---|---:|
| 1 | getInstance() | solid | Actor → CarCCenterManager | 111 |
| 2 | 获取静态单例 mCarCCenterManager | solid | CarCCenterManager → Holder | 157 |
| 3 | 返回唯一实例 | dashed | Holder → CarCCenterManager | 203 |
| 4 | CarCCenterManager 实例 | dashed | CarCCenterManager → Actor | 249 |
| 5 | registerCarCCenterListener(CarCCenterListener, RegisterType#SCRIPT) | solid | Actor → CarCCenterManager | 295 |
| 6 | init() | self | CarCCenterManager | 388–412 |
| 7 | setContext(context) | self | CarCCenterManager | 464–488 |
| 8 | bindRemoteService(SERVICE_PKG_NAME, SERVICE_CLS_NAME) | solid | CarCCenterManager → Context | 540 |
| 9 | 系统创建连接并回调 | dashed | Context → ServiceConnection | 633 |
| 10 | onServiceConnected(name, binder) | solid | ServiceConnection → CarCCenterManager | 679 |
| 11 | mConnected = true | self | CarCCenterManager | 770–794 |
| 12 | linkToDeath(死亡监听) | self | CarCCenterManager | 846–870 |
| 13 | ICarCCenter.Stub.asInterface(binder) | solid | CarCCenterManager → CCenterServiceImpl | 922 |
| 14 | 返回 ICarCCenter 实例 | dashed | CCenterServiceImpl → CarCCenterManager | 968 |
| 15 | registerCCenterListener(ICarCCenterListener) | solid | CarCCenterManager → CCenterServiceImpl | 1014 |
| 16 | 注册完成 | dashed | CCenterServiceImpl → CarCCenterManager | 1107 |
| 17 | notifyServiceConnState() | self | CarCCenterManager | 1153–1177 |
| 18 | notifyListeners() 遍历 mBinderListenerSet | self | CarCCenterManager | 1229–1253 |
| 19 | onRemoteServiceConnected() | solid | CarCCenterManager → ICarCCenterListener | 1305 |
| 20 | 回调完成 | dashed | ICarCCenterListener → CarCCenterManager | 1351 |
| 21 | onServiceDisconnected(name) | dashed | Context → ServiceConnection | 1489 |
| 22 | onServiceDisconnected(name) | solid | ServiceConnection → CarCCenterManager | 1535 |
| 23 | mConnected = false | self | CarCCenterManager | 1581–1605 |
| 24 | notifyServiceConnState() | self | CarCCenterManager | 1657–1681 |
| 25 | notifyListeners() 遍历 mBinderListenerSet | self | CarCCenterManager | 1733–1757 |
| 26 | onRemoteServiceDisconnected() | solid | CarCCenterManager → ICarCCenterListener | 1809 |
| 27 | 回调完成 | dashed | ICarCCenterListener → CarCCenterManager | 1855 |

### 8.4 Alt frame and notes

| Item | Geometry / value |
|---|---|
| Frame | `x=491 y=689 w=1513 h=1176`, label `alt` |
| `[连接成功]` | child of frame; `x=54 y=2 w=1459 h=16` |
| Divider | child of frame; `y=724 w=1513 h=1` |
| `[连接断开]` | child of frame; `y=726 w=1513 h=16` |
| Blue note 1 | `x=530 y=305 w=228 h=37` — 保存业务监听，类型为 Lua 脚本 |
| Blue note 2 | `x=1090 y=550 w=273 h=37` — 调用 bindServiceAsUser 绑定远程服务 |
| Blue note 3 | `x=1620 y=1024 w=248 h=37` — 仅允许注册一个监听（唯一） |
| Yellow note 4 | `x=567 y=1361 w=153 h=37` — 客户端初始化完成 |

## 9. Color tokens

| Token | Light | Dark | Usage |
|---|---|---|---|
| lifeline stroke | `#9370DB` | `#cccccc` | `lifelineColor`, frame stroke |
| message ink | `#333333` | `#cccccc` | message stroke/text, frame text |
| frame fill | `#ECECFF` | `#1f2020` | `fillColor` |
| number fill | `#333333` | `#cccccc` | circle fill |
| number text | `#FFFFFF` | `#333333` | circle font |
| actor fill/stroke | `#ffe6cc` / `#d79b00` | solid | actor header |
| object fill/stroke/text | `#f5f5f5` / `#666666` / `#333333` | solid | object header |
| activation fill/stroke | `#fff2cc` / `#d6b656` | solid | activation |
| note blue | `#dae8fc` / `#6c8ebf` | solid | notes |
| note yellow | `#fff5ad` / `#aaaa33` | `#2a2a2a` / `#cccccc` | final note |

Use `light-dark(light,dark)` for theme-aware colors; it renders correctly in
light and dark themes. Export both PNG and SVG in light theme for review, with a
40 px border and a white background on each. Keep both the source `.drawio` and
the finished sequence `.drawio` in the current working directory; save both
exports in a `png/` folder.

## 10. Extraction notes

- **Compressed diagrams.** A `.drawio` may store the model directly as
  `<mxGraphModel>` or as base64 + raw-deflate text inside `<diagram>`. The
  `dump_sequence_styles.py` script handles both.
- **Labels.** `UserObject` uses `label`; plain cells use `value`. A participant
  or edge label is on the wrapper. An activation has no label. A number circle
  uses `value`.
- **Wrapped cell ids.** The child `mxCell` inside a `UserObject` has no `id`.
  The `UserObject` id is the addressable id. Activation cells are siblings of
  that child, inside the same `UserObject`.
- **Mermaid metadata.** `mermaidId`, `mermaidBaseStyle`, and `mermaidBaseValue`
  preserve the Mermaid source. They are optional and are not the rendered
  style; the child `mxCell` style wins. When authoring from scratch, omit them.
- **Style JSON quotes.** In raw XML, `newEdgeStyle={"edgeStyle":...}` must be
  written as `newEdgeStyle={&quot;edgeStyle&quot;:...}`. `ElementTree` decodes
  it back to `"`.
- **HTML labels.** Use `&lt;br&gt;` in raw XML for a line break; `html=1` on
  the text cell enables it.
- **Coordinates.** Activation geometry is relative to the participant; message
  geometry is absolute on layer `1`. Keep this distinction when moving or
  resizing headers: preserve the lifeline center and activation absolute
  positions, and adjust the header width symmetrically.
- **Header padding.** The target is 10 px between the label text and each side
  border. Measure the rendered text or inspect the PNG; a fixed width is not
  reliable for mixed CJK/ASCII labels.
- **ELK.** Do not run `drawio --layout` on a sequence diagram; it repositions
  lifelines/edges and breaks activation alignment. Use manual coordinates.

## 11. Validation

```bash
python3 scripts/dump_sequence_styles.py assets/test-sequence.drawio
python3 scripts/validate_sequence.py assets/test-sequence.drawio
drawio -x -f png -e -b 40 --theme light -o assets/test-sequence.png assets/test-sequence.drawio
drawio -x -f svg -e -b 40 --theme light -o assets/test-sequence.svg assets/test-sequence.drawio
```

Every finished diagram ships as both PNG and SVG with `-b 40`, `--theme light`,
and `background="#ffffff"` on `<mxGraphModel>`, saved in `png/`. Keep both the
source `.drawio` and the finished sequence `.drawio` in the current working
directory; only the exports go into `png/`. Without the model background the
SVG stays transparent. Do not add `-s` when the 40 px margin must be literal:
the scale flag multiplies the border as well as the content. Do not add `-t`,
which forces a transparent background.

`validate_sequence.py` checks the core invariants: participant lifeline styles,
actor stick figure, activation width/child relationship, message arrow styles,
dashed-return pattern, self-message explicit points, frame structure, number
circle size, and XML well-formedness. It prints warnings for style variants and
things that still need visual inspection (such as exact header padding).
