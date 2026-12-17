# Diagrams and sticky notes

`make_pdf.py` draws these as hand-drawn sketches in `notes.html` and `notes.pdf`.
Write them inside `notes.md`. Build every diagram only from what the lecture says or draws.

## Diagrams

A diagram is a fenced block whose language is `diagram`, with one `key: value` per line.
Every type takes optional `title:` (above) and `caption:` (below, in orange).

### graph (or tree): nodes and edges

```diagram
type: graph
title: BFS from s, level by level
nodes: s a x z d c f v
edges: s-a, s-x, a-z, x-d, x-c, d-c, d-f, c-f, c-v, f-v
highlight: s
labels: s=0, a=1, x=1, z=2, d=2, c=2, f=3, v=3
bands: yes
caption: level = number of moves from s
```

- `nodes:` names separated by spaces (or commas). Keep names short: `s`, `A`, `10`, `root`.
- `edges:` `a-b` is undirected, `a>b` is a one-way arrow from a to b. Separate with commas.
- `root:` the top node (default: the first node). Nodes are placed in rows by distance from it.
- `highlight:` nodes to fill yellow. `colors: v=pink, c=pink` (yellow, blue, pink, green, orange).
- `labels: s=0, a=1`: a small orange number or word beside a node (distance, value, order visited).
- `bands: yes` adds "level 0, level 1, ..." rows. `direction: right` lays rows left to right.
- `levels: e=2` moves a node to a row by hand if the automatic one looks wrong.

### flow (or steps): a process

```diagram
type: flow
steps: take each u in frontier | look at each v in Adj[u] | v has no level? set level, parent, add to next | frontier = next
loop: yes
loop_label: until frontier is empty
caption: one BFS round
```

- `steps:` separated by `|`. Up to 4 short steps go left to right, longer ones go top to bottom
  (`direction: down` or `direction: right` to choose).
- `loop: yes` draws an arrow from the last step back to the first, with `loop_label:`.
- `numbers: no` hides the step numbers (use it for stages rather than an algorithm).

### cells (array, queue, stack): memory you can point at

```diagram
type: queue
cells: s | a | x | z
pointers: front=0, rear=3
highlight: 0
label: queue after visiting s
```

```diagram
type: stack
cells: s | a | z
label: DFS stack (top is last)
```

- `cells:` separated by `|`. Counting starts from 0 for `pointers:` and `highlight:`.
- `indices: yes` writes 0, 1, 2... under an array. `type: stack` draws an open-top container.

### compare: two things side by side

```diagram
type: compare
left: BFS | uses a queue | goes level by level | shortest path in edges
right: DFS | uses a stack or recursion | goes deep first | no shortest-path promise
caption: same graph, two orders
```

- `left:` and `right:` start with a heading, then points, all separated by `|`. 2 to 5 points each.

If a diagram has a mistake, the page shows a red "Diagram error" box with the reason, and
`check_output.py` reports it. Fix the block and run the check again.

## Sticky notes

A blockquote that starts with a bold label becomes a coloured sticky note:

```
> **Tip:** run BFS once from s; every level[v] is then a shortest distance. [46:52](https://www.youtube.com/watch?v=VIDEO_ID&t=2812s)
> **Mistake:** forgetting the visited check makes BFS loop forever on a cycle. [33:47](https://www.youtube.com/watch?v=VIDEO_ID&t=2027s)
> **Exam tip:** BFS is O(V + E). [49:33](https://www.youtube.com/watch?v=VIDEO_ID&t=2973s)
> **Example:** friends of friends on a social network are level 2. [5:53](https://www.youtube.com/watch?v=VIDEO_ID&t=353s)
```

Labels and colours: yellow for **Tip**, **Remember**, **Key idea**, **Important**; green for **Exam tip**,
**Interview**; pink for **Mistake**, **Common mistake**, **Careful**, **Trap**; blue for **Example**,
**Analogy**, **Intuition**. Each sticky note ends with its timestamp link like any other point.

Write `**words**` to mark a key phrase with a yellow highlighter. Use it for at most one or two phrases per topic.
