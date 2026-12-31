# Creature plans

One JSON file per creature, in the same format as the Animals plans: see
[the plan format](../../../Animals/build/species/README.md). The differences:

| Field | Type | Meaning |
|---|---|---|
| `origin` | string | Replaces `scientific_name`. Where the creature comes from and the sources its look follows, written to read after "a legendary creature from": `Greek myth, as Ctesias describes it and archaic Greek bronzes show it`. |
| `individual` | true or false | `true` for one named creature, such as Pegasus or Cerberus, which the prompt names without "a". Its `name` may start with "The" (`The Chimera`), which the prompt writes as "the Chimera". |
| `parts` | list of strings | The parts it has that no animal has, each `kind:value`, for the shared kit: `heads:3`, `tails:9`, `legs:8`, `wings:feathered` or `wings:membrane`, `head:eagle`, `forelegs:lion`, `hindlegs:eagle`, `feet:hooves`, `tail:fish`, `tail-tip:snake-head`, `horns:swivel`, `back:snake-heads`. Empty if it needs none. |
| `folder` | string | The region: `Greek and Roman`, `Europe`, `Middle East and Egypt`, `Asia` or `Americas`. |

`size` uses the same fields as the generator's animals. Where the old sources give no size, the plan picks one that
sits well beside the animals, and `size_notes` says so. `features` says where the colours come from: the sources, old
artwork, or a choice. `sources` lists the Wikipedia article and at least one primary text, museum object or scholarly
page. `avoid` steers away from well-known modern versions of the creature without naming them; the notes behind those
lines are in [`../fact-check.md`](../fact-check.md).

[`make_prompts.py`](../../../Animals/build/make_prompts.py), in Animals, checks these plans and writes this collection's
`build/prompts/` from them. Run it after any change, and never edit `build/prompts/` by hand.
