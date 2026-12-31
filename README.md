# aula_connect

A Python client for [Aula](https://www.aula.dk), the Danish school and institution platform. It
logs in through MitID - with the MitID app's QR code or code - and reads the children's
profiles, daily overviews (presence), calendars, birthdays, messages, notifications, weekly
plans (Meebook, EasyIQ, MinUddannelse), newsletters, the news feed's posts, the gallery's albums
and pictures, and the days and hours the institutions are open into typed models.

It is asynchronous, and runs on the [aiohttp](https://docs.aiohttp.org) session the caller gives
it. A login's cookies are its own, so each login and each client has a session of its own, not one
shared with other services:

```python
import aiohttp
from aula_connect import AulaClient, AulaLoginClient

async with aiohttp.ClientSession() as session:
    login = AulaLoginClient(session, mitid_username="...")  # approve in the MitID app
    tokens = (await login.authenticate())["tokens"]
    client = AulaClient(
        session,
        access_token=tokens["access_token"],
        refresh_token=tokens["refresh_token"],
        expires_at=tokens["expires_at"],
        mitid_username="...",
        login_client=login,
    )
    data = await client.login()
```

While the login runs, `login.get_qr_codes_svg()` gives the two QR codes to show in turn for the
MitID app to scan.

## What a guardian does in Aula

> **Warning: none of these writes has been sent to the real Aula yet.** They are built from what
> Aula's own web portal sends, and tested only against the simulated Aula. Until each has been
> tried once against a real account, treat it as untested.

Each write is sent once: never again after a failure of the network or of Aula's server, as Aula
may have done it, only once more where Aula refused the access token, once it is renewed. That
holds at the HTTP layer too: aiohttp sends a PUT or DELETE again by itself when its connection
breaks, so the library's own sessions, Tabulex's among them, carry the middleware `sent_once`
(`aula_connect.http`), which raises `NotResentError` instead; Aula's writes are POSTs, which
aiohttp never sends again. A write that went out and got no answer, or one telling the server failed on its own side, raises
`WriteUnconfirmedError`: it may or may not have been done, and only reading again tells. Any other
failure - Aula not reached, or refusing it - is raised as it is, and nothing was done. A write
is not kept with the answers (below), as it may hold what the user wrote. What Aula's portal would
not send is refused with `ValueError`, before anything is sent.

- **Presence module.** `get_presence_configurations(children)` tells, per child, what the
  guardian's dashboard may do with each part of Aula's presence module, its coming and going,
  such as `report_sick` or `vacation`: `deactivated`, `readable` or `editable` (unknown, and not
  editable, where Aula names another), and the ways home it offers the child (`activity_types()`:
  picked up, deciding itself, sent home, going home with another child).
- **Reporting sick.** `report_sick(child)` reports the child sick today, once, and
  `undo_sick(child)` takes it back where that can be done. `get_sick_report_route(child)` says
  where a child is reported sick:
  - `AULA`: in Aula's presence module, where the guardian's dashboard may change `report_sick`.
    Aula then informs the daycare or after-school staff only, never the school; `undo_sick` takes
    it back where Aula tells the child as sick today.
  - `TABULEX`: otherwise, where the login has IST's widget into Tabulex. The child is found in
    Tabulex's parent portal by its whole name - Tabulex's first name holds every given name -
    else by its first name, and only at the institution Aula has it at, Tabulex's school code
    being Aula's institution code; then it is reported sick there for today. Tabulex takes no report back: `undo_sick` raises
    `SickReportFinalError`.
  - `NONE`: otherwise. Reporting sick raises `NoSickReportRouteError`.

  `sick_route_of(configurations, child, has_tabulex)` gives the same route from the child's
  presence configurations and whether the login has IST's widget, asking Aula nothing.

  `check_sick_report(child)` tells what a report would do without sending anything: the route,
  whether the child is found there (in Tabulex, by its name), whether it is reported sick there
  today already, the request a report would send, and whether the child is found there at the
  institution Aula has it at (in Tabulex, where its school code is Aula's institution code).

  Telling the school is a message to the teachers, a separate step.
- **IST's Tabulex.** `async with client.tabulex() as tabulex:` logs in to Tabulex's parent
  portal through the login's widget, with a new widget token, on a session of its own, closed
  after it. `children()` lists the children the guardian has access to, each known by its CPR
  number, a credential here: never logged, and hidden in what the client keeps;
  `today(child)` and `tomorrow(child)` tell what Tabulex has of its absence, and whether it is
  `sick` as the portal itself tells it; `school_days(child)` whether each day of its week is a
  school day; and `report_sick_today(child)` reports it sick, once. Each request is sent as the
  portal's own app sends it, with the XSRF token the portal set; a failure raises
  `TabulexError`, whose text holds none of Tabulex's data, and a sick report that went out without
  a good answer `WriteUnconfirmedError`, as Aula's writes do. Tabulex's answers are kept with
  Aula's, and `read_everything` reads its children and their days.
- **News feed.** `get_posts(profiles, limit=20)` reads the newest posts: each
  one's title, text (HTML), when it was written, whether it is important and from when to when,
  its author, the groups it is shared with, the children Aula relates it to, and what is attached;
  and `last_seen`, which Aula moves to the moment of every read, so it tells nothing new. What is
  new to the guardian is what Aula's notifications are about, a post's naming its `post_id`.
  `get_post(post_id)` reads one post alone, as Aula's portal does when it is opened; that may
  tell Aula the post was read.
- **Gallery.** `get_albums(profiles, limit=20)` reads the newest albums shared with
  the children, asked for them alone as Aula's portal asks for a guardian: each one's title, description, when and by whom it was made, and
  small pictures of it; `get_album_media(profiles, album_id, index=0, limit=60)` an album's
  pictures and videos, the newest first, each with a picture of it at two sizes, its file, the
  children tagged in it - by id, and every child tagged by name in `tagged` - and who put it there, with their role. Aula's links to them expire. What is new is what Aula's notifications of
  the area `Album` are about, each naming its `album_id` and `media_id`. `get_media(media_id)`
  reads one picture or video alone, None where Aula has deleted it.
- **Notifications.** `get_notifications(children)` reads the user's notifications about the
  children, each into the model of its event type, one for each of the 62 Aula's own web app
  knows, whatever area it comes from; one of a type not known into the model of its area. A model
  has only the fields Aula was seen to send of its kind or its web app reads of it, each None
  where Aula leaves it out or sends a value of another kind. One of a type and an area not known
  is read all the same, its area and event type unknown (`docs/aula-notifications.md`).
- **Seen.** `delete_notifications(notifications)` tells Aula the guardian has
  seen what they are about, as Aula's portal does when a post or a picture is shown: Aula deletes
  them, and the post or picture is new no more. Each is deleted with its twin, the same
  notification shown as a badge or as an alert, found among those last read by the first two
  parts of its id; the notifications deleted are given back.
  `clear_notifications(modules)` clears parts of Aula as its portal's "clear notifications from"
  does: Aula deletes the badges of their areas (`NotificationModule`: messages, calendar,
  overview, gallery, documents and presence).
  `mark_album_opened(album_id)` deletes what opening an album in Aula's portal deletes: its
  notifications that it was shared or had pictures added; `mark_media_shown(media_ids)` what
  showing pictures and videos deletes: the badges of those new and of those a child is tagged
  in, not their alerts. Each looks among the notifications last read, or those given, and
  deletes those and no others.
- **Closed days and opening hours.** `get_closed_days(children)` lists the days the children's
  institutions are closed, such as a holiday, by name; `get_opening_hours(children, start, end)`
  their hours day by day, a day the institution is closed among them.
- **Vacation and time off.** `get_vacations(children)` lists the vacations registered;
  `add_vacation(children, start, end, comment="")` registers one, whole days from `start` to
  `end`: the start today or later, the end at most a year after it, the comment at most 250
  characters; `delete_vacation(vacation_id)` deletes one of the login's children's, where Aula
  lets it be changed.
- **Vacation requests.** `get_vacation_requests(children)` lists the
  institutions' requests, each with `missing_answer` and its `response_deadline`;
  `get_vacation_request(response_id)` reads one with its answer as it stands; and
  `answer_vacation_request(response_id, days, comment="")` answers it, for each weekday of its
  period from today whether the child comes, with entry and exit times where the request asks
  for them, while its deadline has not passed.
- **Planned coming and going.** `get_presence_plans(children, start, end)` reads the
  children's plans day by day, a week at a time from its Monday as Aula's portal does: how each
  goes home, when it comes and goes, who fetches it, the comment, a spare time activity and the
  plan's repeat. `save_presence_plan(child, change)` saves a child's plan for a weekday from today
  to a year ahead, once or repeating weekly or every other week, as Aula's portal builds it: the
  times only where the guardian's dashboard may change them, and only what the institution
  offers. `get_presence_plan_overlap(child, day, repeat_pattern, repeat_to=None)` gives the
  period of plans a repeat would overwrite, and `delete_presence_plan_repeat(child, plan_id,
  day)` ends a repeat from a day on; `change.saved_in(plan, configuration)` tells whether a plan
  read holds what the change sent, its default times and words' spacing aside. Each change needs the child's
  `has_custody_or_extended_access`. Opening hours, closed days and vacations are not checked:
  read them first.
- **Invitations and meetings.** `get_event(event_id, occurrence=None)` reads one
  event as Aula's portal does when it is opened, an occurrence of a repeating one by its day
  (`occurrence` of an event listed or read: the day it starts in the institution's time zone): the
  invitations and their answers, whether it asks how many come and how many may, and a meeting's
  times, each with how many more can book it, whether the organiser blocked it, and the children
  it is booked for. `answer_event(event_id, answer, occurrence=None, adults=None, children=None)`
  answers an invitation `accepted` or `declined` (`EVENT_ANSWERS`), for one occurrence or, where
  Aula allows it, the whole series, with from 0 to `PARTICIPANTS_MAX` adults and children where
  the event asks, at least one when accepting, and no more than there is room for.
  `book_meeting_time(event_id, child, slot_id, index)` books a meeting's time for a child invited
  to it, `move_meeting_time` with the same moves the child's time booked to another, and
  `decline_meeting(event_id, child)` declines the meeting for the child, its time booked given
  up: Aula's portal warns that this declines it for every guardian, and that no time can be
  booked after. Each is refused once the deadline has passed. A time full as Aula told it, or
  taken meanwhile, raises `TimeSlotTakenError`.
- **Who fetches.** `get_pickup_responsibles(children)` gives the people Aula
  relates to each child and the names saved for it; `add_pickup_name(children, name)` saves a
  name of 2 to 100 characters for the children, and `delete_pickup_suggestion(suggestion_id)`
  deletes one saved for the login's children. `get_go_home_with(child)` lists the children a
  child may go home with, each named as a plan names it (`exit_with`). `parse_person_label(text)`
  splits such a label into the name and the text in parentheses after it: "Mette Hansen (Mor)"
  is `("Mette Hansen", "Mor")`, and a label without one is its name and None.
- **Contact lists.** `get_groups(children)` gives the groups each child is in,
  such as its class and its after-school club, by the child's id, the one Aula's portal shows
  first marked `default`; `get_contacts(group_id)` the guardians of a group's contact list by
  name, each with the children they are a guardian of and what they let Aula show of how to reach
  them - address, phone numbers and email, left out where Aula says the user may not see them -
  read 20 at a time as Aula's portal does; `get_contacts(group_id, "child")` the group's children
  instead, as Aula's portal lists them first, each with its `guardians`, what each is to the child
  and how to reach them, the same way. Each person has the address of their picture
  (`picture_url`), as the sender of a message has, a post's author (`author_picture_url`) and
  who made an album (`creator_picture_url`): Aula's own link, which expires, or None where they
  have no picture. The contact lists hold other families' personal data: what
  reads them keeps them no longer than it shows them, and the client keeps no answer of them but those
  `read_everything` and `read` read, until `responses` or `read` has given them.
- **Messages.** `get_message_threads()` gives the newest page of threads, and
  `threads_about(child, wanted=())` those about the child, in Aula's order, then those of
  `wanted` about it found further back, the newest page read once;
  `get_message_thread_page(page)` the page of threads by its number, 0 the newest, with `more`
  saying whether Aula has more after it, as Aula's portal reads on when its list is scrolled to
  the bottom; `find_thread(thread_id)` a
  thread by its id from further back too, the list read a page at a time as Aula's portal does,
  and `find_threads(thread_ids, first=None)` several, the list read once until all are found,
  `first` a newest page read already and not read again; `get_messages(thread)` a
  thread's newest page of messages, each sender with their role (`employee`, `guardian` or
  `child`) - a thread marked sensitive is never read, as Aula asks for it to be read in Aula
  alone. `reply(thread_id, text)` sends plain text to everyone still in a thread, as HTML
  paragraphs, at most 6600 characters, and gives the id of the message sent, as Aula answers
  with it. Neither marks a thread read: `mark_thread_read(thread)` does, to its newest message,
  as opening it in Aula's portal does, and `mark_read_to(thread_id, message_id)` to a message
  known already, such as the one just sent.
- **Probing the widgets' services.** `probe_widgets(reads=())` learns, in one run, how each
  widget that logs in to a service of its own (an `sso` widget, such as IST's into Tabulex) logs
  the guardian in, and what that service loads and answers. For each, it posts the widget's form
  as Aula's portal does on a desktop, with a new widget token, and follows the chain as a
  browser does: redirects, a form of hidden fields the page submits as it loads (by an inline
  script, its body's `onload`, or a script it loads, as SimpleSAMLphp's `post.js` does), a meta
  refresh, and a script's plain redirect. It goes at most 25 steps, on any host but the logins
  of Aula, MitID and UniLogin themselves, which it never enters. At the page the chain ends at:
  - it reads the scripts the page loads, from any host but those logins;
  - it finds every address the page's and scripts' code names - a path the code joins a value
    to, as in `'/api/children/' + child.Cpr`, with that value's name as a placeholder - and
    reads with GET, sent as the app's own requests are (with the XSRF token a site set, as
    AngularJS sends it), those on a site the chain reached whose path names no change (no
    delete, save, send, report, log off and the like, in English or Danish): those like an API's
    first, a relative one against the page's base and each API base the code names, at most 60;
    then, at most 20, those whose placeholder (`{childId}`, `:id`) or query (`?barnId`) a key of
    an earlier JSON answer fills; once an answer hands out a token, the reads after it send it as
    a bearer token, as an app does;
  - then it reads each of `reads` with GET, an address or a path against the page, at most 30.

  A widget's probe reads no more after 150 seconds, and counts what it did not read. It posts
  nothing but the widget's form and the forms the chain's pages submit by themselves. Its
  report, kept as `widget_probe`, tells for each widget:
  - each step's method, host, path, the names of its query and form fields, its status and
    content type, where it went on to and how, the names and domains of the cookies set, and
    how each page is built: its title and headings, its forms' fields by name and type, the
    scripts it loads, its own code with every string masked but an address's host and path,
    and a meta refresh or script redirect;
  - the hosts reached, the cookies held at the end by name and domain, and every address the
    code names, a query's values left out;
  - the scripts' text, every run of 40 letters and digits masked;
  - for each read, the address as the code names it (a value filled in told as `«name»`), its
    status and content type, where it redirected (not followed), and its answer: JSON by the
    type at each place and pseudonymised as `responses` pseudonymises Aula's, an HTML page as
    above, a script's text as above, anything else by its length.

  A title or heading has each number of four digits or more and each long run masked. Never a
  value of a token, cookie or field.
- **The child's picture.** `get_profile_picture(child)` reads the child's profile picture anew:
  its `url` expires within about an hour.

## What Aula sends

A client keeps the newest answer to each request it sends Aula and its widgets, with its headers
and when it came, and the newest failure of each request that failed - an error's status, or an
error in place of an answer, such as a timeout - even where a later answer succeeded. It keeps
them in memory only, 200 answers and 50 failures at most, and never a request's headers nor a
write, nor a contact list (below). To see
what Aula sends, read everything once and take the answers with who someone is replaced:

```python
failed = await client.read_everything(start, end)  # what could not be read, and why
answers = client.responses(key)  # key: bytes kept secret, the same each time
```

`answers` holds Aula's API version, whether reading moved Aula's marks of what was seen
(`read_marks`: the news feed's last seen, the threads read, the notifications waiting, each read
twice), each request with its answer,
and the type at each place of each kind of answer and of each kind of notification, to see where
Aula has changed, and where the ids of one answer were seen in another, by their places only
(`docs/aula-shapes.md`). All the answers say is replaced, but how they
are built, so that they can be shared in public: every value gets another of the same length and
kinds of characters, the same one wherever it is and for as long as the key is the same, so that
what belongs together still does.

- Every word of every text, word by word, with capitals where it has them: names, messages,
  titles, notes and the rest.
- Ids, under their keys - an institution's and a municipality's code among them - and inside texts
  and links, and numbers that are known ids.
- E-mail addresses, phone numbers and CPR numbers anywhere, and addresses under their keys.
- The site of every link but Aula's and its widgets', the words of its path, and its query, as it
  can sign the link.

Kept is what tells how an answer is built: the keys; the values of a kind Aula names, such as a
message's type, a notification's area, a role or a status; names in code such as
`NewMessagePrivateInbox`; HTML's tags; dates and times; and numbers that are no ids. The path and
query of a request the client sends are kept but for their ids.

The MitID username and every token the client holds are hidden wherever they stand, as is what
a request for a token answers, and any value under a key of a secret, a cookie among them, or that
looks like a token: a text becomes as many "x", a number as many 9s.

The messages of every thread on the newest page already read by its own read mark are read, but
never those of a thread unread, nor of one Aula marks sensitive, which the client never reads. The
contact list of children of every group of the children is read, its first page, and kept only
until `responses` has given it, replaced as every answer is.

Every value Aula sends for an enumeration - a child's presence status, a kind of opening hours, a
lesson's status, an event's type, an invitation's answer and the guardian's answer to an event,
a way home, a plan's repeat, a weekly plan task's type, a message's type, a notification's area,
event type and type, a permission of the presence module - is read as one of its members, or,
where it names none, as `AulaUnknown`, with the method and the key Aula sent it under (`field`,
such as `"presence.getDailyOverview status"`) and Aula's raw value: unknown is never None, which
means only that Aula sent none. A value that is no number, truth value or name is kept as the name
of its type, such as `"dict"`; where Aula sends none of a value a field must have, it is unknown
as `"NoneType"`, and noted as of a shape not known.
`unknown_values(model)` lists the unknown values in a parsed answer, and
`known_value(field, value)` tells whether a value is one of the members of a field's
enumeration. A daily overview (`get_daily_overviews`) is Aula's present registration of the child:
its times are those of the child's last registration and name no day, and its status is None
where Aula sent none.

`client.anomalies(since=None)` names what Aula sent that the client does not know or could not
read, each `Anomaly` once with its `kind`, its `detail` and when it was `last_seen`, the latest
first: a value of an enumeration not known (`unknown_value`, once for each `field` and `value`),
a notification whose area is missing or no name, an answer that could not be read, an answer in a
shape other than the one known (`docs/aula-shapes.md`), a version of Aula's API the client was not
made for, met again at each login while it lasts. None tells any of Aula's data but an
enumeration's raw value, so a caller can show them and ask for the answers when Aula changes; `since`, a time with its zone,
leaves out what was not met again since. A later minor version may add a kind, never rename or
remove one, so a caller handles a kind it does not know.

`client.read(method, params, key, reveal=False, body=None)` asks one method of Aula's API that
only gets, and gives its answer as `responses` gives one. `aula_connect.methods` lists every
method known to exist, and how each is asked (`docs/aula-methods.md`). A listed method is asked with its verb: GET, or POST with `body` as
JSON, such as `calendar.getEventsByProfileIdsAndResourceIds`. One not listed is asked with GET,
or POST where `body` is given, where it is named as one that gets, `<area>.get<What>` or
`<area>.find<What>`. `reveal` keeps the values under the keys it names as Aula sent them, such as
`["widgetCategory"]` to see a field of a module not known yet, or the whole answer with `True`;
the MitID username and every token are hidden all the same. What is revealed is no longer
anonymous: share it only in private. It raises `MethodRefusedError`, asking Aula nothing, for a
method that changes Aula, hands out a token, or gets the text of messages or secure documents,
whatever the case of its name; for a listed method asked with the other verb; and for `params`
or a `body` that name a method or a token.

`aula_connect.testing` has a simulated Aula for tests, on local test servers:
`SimulatedAulaLogin` answers the whole login chain - Aula's OAuth, UniLogin, NemLog-in and a
simulated MitID - and `SimulatedAulaApi` Aula's API and its widgets, with the data a test gives
it, and keeps what the writes above change, refusing a body Aula's portal would not send as Aula
does, with HTTP 400 and code 40; `failing_writes` makes it answer a write, by its method, with
HTTP 500, after doing it (True) or without doing it (False); it lists the threads a page of `threads_per_page` at a time,
each page saying whether more follow. `SimulatedTabulex` answers IST's and Tabulex's login chain,
the portal's API and another widget's service under made-up host names, reached through its own
`session()` only; `refuse_reports` makes it answer a sick report with HTTP 500 without taking it,
and `fail_after_report` after taking it. Each checks the cookies, tokens and proofs the real one checks, and takes a
`mitid_connect.testing.Network` that gives each answer a latency and fails a share of them, for
stress tests.

## Origin and licence

The login and API client come from the Home Assistant integration
[HairingX/aula](https://github.com/HairingX/aula), itself changed from an earlier Home Assistant
integration for Aula under the GNU GPL, and are licensed as it is: GNU GPL v3.0 or later
(`LICENSE`); they have been changed since. MitID itself is reached through
[mitid_connect](https://github.com/HairingX/mitid_connect).
