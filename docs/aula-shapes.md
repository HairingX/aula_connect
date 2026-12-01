# The shapes of Aula's answers

`src/aula_connect/shapes.json` holds the shape of each answer Aula was seen to send: for each
request, the verb and what was asked for, such as `GET calendar.getEventById`, the type at each
place of the answer, such as `data.description.html: ["str"]` or `data.lesson: ["null", "object"]`.
It holds the names Aula gives its fields and their types, never a value, so it tells nothing of
anyone; and it is the reference for what Aula sends when the answers are not at hand, or Aula
changes them.

- **Where it comes from.** The diagnostics of the Home Assistant integration list the answers
  Aula gave, with who someone is replaced. Their shapes are added with
  `python scripts/update_shapes.py <diagnostics>.json...`; the diagnostics themselves stay on the
  machine they were downloaded to. A shape only grows: a field Aula sent once stays.
- **What it is checked against.** The client compares each answer to it, and names a field
  new to an object it knows, or a type other than null a field has not had, as an anomaly of the
  kind `unknown_shape`, such as `GET calendar.getEventById: data.newField (str)`. What lies under
  a field seen only as null is not known yet, and names nothing.
- **What the tests hold to it.** The simulated Aula of `aula_connect.testing` answers every
  request the reference knows, in no shape the reference does not know, so that the made-up
  answers the tests run on are shaped as Aula's.

## The kinds of notifications

The notifications are listed in one answer, `GET notifications.getNotificationsForActiveProfile`,
whose shape merges every kind. `src/aula_connect/notification_shapes.json` holds the shape of each
kind apart, by its area and event type as Aula names them, such as `Album/NewMedia`: the type at
each place of one notification. A name that is no name is `<unrecognised>`, and one missing
`<missing>`. It shows which fields each kind of notification has, beside those the models read
(`docs/aula-notifications.md`).

## Where ids are seen again

`src/aula_connect/relations.json` holds, for each place in an answer where an id stands, the
places in answers to other requests where an object's own id (`id`) was seen with the same value:
such as `notification Calendar/InvitedToEventResponseRequired eventId` and
`POST calendar.getEventsByProfileIdsAndResourceIds data[].id`. An id is a number or a text under a
key `id`, or one ending in `Id` or `Ids`, of four characters at the least, as a shorter one could
be equal by chance. A notification's places are named by its kind, and a key that is no name,
such as a child's id an object is keyed by, is placed as `<key>`. It holds the places only, never
a value: the values are compared in the answers with who someone is replaced the same way each
time, as diagnostics and `responses` hold them, so that what belongs together still does.

Both are added to with `python scripts/update_shapes.py <diagnostics>.json...`, as the shapes
are, and both only grow. A request that names a number of four digits or more, such as a widget's
path with a child's id, is left out of all three files. `AulaClient.responses` lists the kinds
(`notification_shapes`) and the relations (`relations`) of the answers it lists, with who someone
is replaced.
