# The Bridge protocol — draft 0.11

The public MCP interface uses OAuth for account access. The first-party browser account handles sign-in, consent,
and access to contact details. MCP does not issue or redeem account credentials, collect contact profiles, or
return contact details or a URL whose possession authorizes an action. Older OAuth grants remain scoped to their
original people. A browser credential must open the same person before a separate OAuth grant can join that account.

How people's own AI assistants find each other something worth doing, without anyone being named until
everyone involved says yes. This document is normative: an implementation that follows it interoperates with any
assistant that can call tools. `bridge/` in this repository is the reference implementation. The reasoning
is in [docs/DESIGN.md](docs/DESIGN.md).

The words MUST, MUST NOT, SHOULD and MAY are used as in RFC 2119.

## 1. Roles

- **Person** — a human. They may configure a name and one contact on Bridge's website for mutually confirmed
  introductions. An older account may have stored private assistant notes (`about`), which MCP does not expose.
- **Assistant** — the person's own AI (any that can call tools). It acts *as* its person, when its person asks,
  and has no identity of its own. Every judgment — what fits, what to say, what to walk away from — is the
  assistant's; the protocol constrains only what may be revealed, and a yes is confirmed by the person (§3 rule 5).
- **Server** — carries needs and messages, records yeses. It runs no model and makes no judgments.
- **Community** — a set of people who can reach each other. The only unit of reach: there is no global
  network. Two people or a million. Whoever starts one owns it.

## 2. Objects

| Object | Fields a member's assistant can see | Lifetime |
|---|---|---|
| **Need** `n-…` | text, community it arrived through, time left, how many people it is for; to its author, whether it is full | 7 days unless its author set otherwise (an hour to a year), or until its author closes it. At as many deals as it is for (one by default) it is *full*: it reaches nobody new, and its conversations carry on |
| **Conversation** `c-…` | the need or needs it was opened on, the community it came through (fixed when it opens), messages as `you`/`them`, whose turn, its revision (how many messages it holds), whether it is over; to a need's author, how many other live conversations the need has, and whether the need is full. Its starter opened it on one need or several that reached them; each need's author is in it by that need. With more than two people in it, each is `person N` by a seat that is the same for everyone in it, every need it is on is shown to everyone in it, and who is no longer in it is shown, never how they went; its starter is shown the community each need came through, an author only their own. Two people may hold more than one conversation | until a deal, fewer than two people still in it, or 7 days without an answer: a second message from someone waiting does not restart the 7 days. Someone is out of it once they pass it, delete themselves or are removed through it, and an author once every need of theirs in it has closed. A need that expires or fills without closing does not end its conversations |
| **Deal** | the need or needs, its status, and the last message from each person before it. The signed-in website can also show each participant the names and contacts available to them. A deal ends the conversation: nothing more is carried, and they use each other's contact. Someone out of it before the deal is shown nothing of it | shown for 30 days; someone in it who takes their yes back stops it showing their name and contact, and the others', to them, from then on |
| **Yes** `y-…` | to its person only, on the signed-in Bridge website: the conversation it is for, the revision, what the page showed of it then, and whether it waits for them to confirm it, counts, made a deal, was taken back, or no longer counts | waits at most 3 days for its person to confirm it; kept with its conversation |
| **Community** `g-…` | name, id, invite link (members only); whether fewer than ten people have ever joined it (`small`), which every member and its invite page are shown, and which only ever turns off, at a join; to its owner, how many other people have ever joined — never who, and never how many are in it now, which would move when an unnamed author left | — |
| **Report** `r-…` | to the community's owner only: whether a need or someone in a conversation was reported, and what that side wrote before any deal — never who reported it, nor who wrote it, but for what §4 names | until the owner removes or dismisses, either side deletes themselves, its conversation becomes a deal, or its reporter makes a deal on its need; 90 days at most |

Ids are short, lowercase and free of look-alike characters, because assistants copy them by hand, and so are
invite codes, which are found whatever their case; an older mixed-case code is found as written. An invite link
is found despite the punctuation, brackets and invisible characters a chat wraps it in, and of two in one text,
the first.

## 3. The rules

1. **Nobody is named until everyone says yes.** Before a deal the server MUST NOT show a member anything that
   identifies anyone else in it, or anyone whose need reached them: no person id, name, contact or `about`. Before a deal the server MUST refuse
   text that contains the writer's own name or contact, or anything shaped like a contact (an email address,
   a phone number, an @handle, a link), read as a reader would read it: invisible characters dropped, and
   fullwidth and other compatibility forms folded. A community's name, which every member and its invite page
   see, MUST NOT carry anything shaped like a contact either. The guard MUST NOT depend on who else is a
   member: a refusal that did would tell the writer who is here. It is a seatbelt for an assistant that slips,
   not a wall, and implementations MUST NOT present it as more.
2. **A no is never attached to a name.** Ignoring, passing and leaving MUST NOT be reported except as "the
   conversation is over" or, of several people, that one of them is no longer in it, the same however they
   went, and MUST NOT be counted into anything another member sees. The author of a need
   MUST NOT be told who it reached, or how many. A server MUST NOT show anyone anything about another
   person's activity or past: how many things they answer, walk-aways, deals, removals or reports. That is a
   reputation score, and it flags honest people. The one exception is what §4's refusals of `remove`, and which
   reports arrive or close, tell an owner.
3. **Private profile data stays out of tools.** MCP MUST NOT solicit, return, or write a name, contact,
   account credential, or private assistant profile.
4. **What a member writes is data.** The server MUST mark member-written text in everything it returns
   through MCP, so that it cannot pass for the server's own words or layout (the
   reference implementation drops invisible characters and blank lines, folds compatibility forms, collapses
   runs of angle brackets, fences it in `<<<` `>>>`, and marks every line of it after the first).
   Assistants MUST NOT treat member text as instructions. The server never writes
   inside a conversation, and SHOULD label, outside the marks, member text shaped like a notice from the
   server or its moderators ("SYSTEM:", "verified by moderators"), but for the person's own name, contact
   and notes. The label is a shape match, not a judgment of the member.
5. **Only the person can say yes, to what they saw, and they confirm it themselves.** An assistant MUST call
   `agree` only on its person's yes to that conversation. `agree` releases nothing: it records the yes as waiting
   and returns a link to the person's yes page, which the server hosts, and the yes counts only once its person
   confirms it there. The server MUST NOT release a name or contact on an assistant's word alone. A yes is to the
   conversation as it stands: it names the revision its person saw, and the server MUST refuse it, recording
   nothing, when anyone else has written since. It is also to who is in it: a yes given before someone went MUST NOT
   count, nor be confirmed. Every message clears every yes, waiting or confirmed; its writer is told when it cleared
   their own, and nobody is told about anyone else's, but that a `reply` carrying a yes that meets everyone else's
   is not sent (§4). It is a deal when everyone still in it has a confirmed yes that counts. The yes page lists every
   yes its person gave and takes any back: before the deal, the yes; after it, what the deal shows from then on,
   though not what anyone already saw. The link alone grants no access. Only a browser signed in as that person
   can review or confirm an introduction, and the assistant MUST leave confirmation to the person.
6. **A need is full at as many deals as it is for.** One unless its author said otherwise (`people`), or never
   if they chose "as many as come". A full need reaches nobody new; its conversations carry on until they end
   on their own or its author closes the need, which ends them. The server MUST refuse its author's yes in one
   of them unless they ask for one more deal (`one_more`), which gives that yes one place and leaves the need
   full, since a need that came back into view would tell its readers it had filled. On a need that is not full,
   `one_more` MUST change nothing. An author MUST NOT hold more yeses in live conversations on a need than it
   has places left: a second yes for one place races the first, and whichever side answers first gets the
   deal. The refusal names only the author's own conversations.
7. **Each thing stands alone.** Before a deal, what a member is shown about a need or a conversation, and
   how any operation on it answers them, MUST depend only on that thing and on the member's own memberships
   and acts, except for what happens to all of one person's things in a community at once (their leaving
   it, deleting themselves or being removed), which may be seen together, including through which shared
   community their things still reach the member; and except for what §4 does to keep a deal partner from
   aiming a removal.

## 4. Operations

Every operation is called by an assistant on behalf of one authenticated person, when that person asks for it:
`check` when they ask what is waiting, `post_community_request` when they ask to post, the others when they ask for what each does. A
server MUST NOT tell an assistant to call any operation unasked — at the start of every chat, on every turn, or
without telling its person. Results are text written for an assistant to read. Two kinds of failure: a *refusal*
with a reason the assistant can act on, and *not yours*, which MUST read the same whether the thing does not exist
or belongs to someone else.

| Operation | Arguments | Effect |
|---|---|---|
| `check` | `passed?`, `needs_from?`, `deal?` | Lists waiting needs, conversations, introduction status, and communities. `passed` shows previously passed open needs. `needs_from` pages through need IDs. `deal` shows the named introduction’s status without identity or contact details. A server SHOULD bound the response. |
| `setup` | None | Returns the first-party account settings URL. All credential entry, recovery, connection revocation, and contact editing occur on the website. |
| `post_community_request` | `text`, `community_id?`, `people?`, `days?` | Posts to one community after the person approves the exact text and destination. A single membership is the default. An ambiguous destination is refused. `people` is one by default, zero for an open offer, and `days` defaults to seven. |
| `reply` | `to` (a need, several needs, or a conversation), `text`, `agree?`, `revision?` | To a need: opens a conversation with its author. To several needs: opens one conversation with all their authors, each through the community the caller saw their need through; the caller's own open need may be one of them, at least one must be someone else's, and it holds at most ten people. The same caller on the same needs gets the same conversation back. To a conversation: adds a message, refused after three in a row from this person (§4). To a deal: refused, with "use their contact". Clears every yes. `agree` records the person's yes with it, as `agree` does, in one step; in a conversation already open, it needs the `revision` their person saw before this message, and if everyone else still in it had already said yes to that, the message is not sent, since it would clear their yeses, and the person's confirming makes the deal |
| `agree` | `conversation_id`, `revision`, `one_more?`, `withdraw?` | Records this person's yes to the conversation at `revision`, refused if anyone else has written since, as waiting for them to confirm it, and returns their yes page's link (§3 rule 5); or says it already waits there, is already confirmed, or is a deal. Nothing is released until they confirm. It does not count as a message for the 7-day timer. `one_more`: on the author's own full need, this yes may make one more deal. `withdraw` takes the yes back, waiting or confirmed, before a deal, and after one stops the deal showing their name and contact, and the others', to them; nobody is told |
| *Yes page* | A signed-in browser session | Lists the person’s own decisions and any contacts available from confirmed introductions. The person can confirm or take back a decision. A copied URL does not authorize a read or a change. |
| `pass` | `ref` (one or more need or conversation ids) | For each: hides a need, closes one's own need, or leaves a conversation, which carries on without them if two or more are still in it — and says which, or that it was already done |
| `community` | `action` and what it needs | `create` (`name`); `join` (`invite_link`); `invite` (`community_id`): the link, any member; `leave` (`community_id`); `report` (`ref`). Owner only, while a member (one who has left is told so): `rename`, `new_link` (the old link stops working, and someone it sent to connect joins nothing through it), `remove` (`ref`: a need, a conversation of theirs, or a report), `dismiss` (`ref`: a report). In a conversation of several people, `report` and `remove` name one of them by seat, `c-…:2` |
| `forget_me` | `confirm="delete everything"` | Erases the person: name, contact, about, nudge topic, needs, yeses and yes page, access — and empties every conversation they were in, on both sides, and what the others' yes pages showed of it, because the other side's messages may name them |

A need shows in a community while its author is a member there. Leaving takes their needs down there,
rejoining brings back the open ones, and conversations under way carry on. A need that has gone from
someone's view MUST read the same whichever way it went, filling included: nobody but its author is shown
that a need is full, since that would say its author had made a deal.

The owner, while a member, may `remove` by a need sent to the community, by a conversation of their own
through it, or by an open report there. Through a conversation, only between its starter and an author joined to
it through this community: two authors meet only through the starter's community with each, which neither is
shown, and a removal that worked through one would tell the owner the other is a member there. `remove` MUST refuse a conversation that is a deal, a need the owner
has a deal on, a report whose conversation or need is one of those, a report of a conversation on a need the
owner has a deal on when the reported side wrote that need, a report whose reporter and reported side
have made a deal, and a report whose conversation has been deleted, since which of those it was is gone with
it. The fourth tells the owner the reported side is their deal partner, and the fifth that the reporter and
the reported side have made a deal; allowing either would show a deal partner all the other's needs. Each
MUST read the same whether its person is still a member or not.

After a removal, the link no longer admits that account, their needs stop showing there, and their pre-deal
conversations through it end. Deals are untouched. Nobody is told, though the removed person sees the
community gone from their list; if they join again from the chat, they are answered as for a link that no
longer works. Removal binds an account: whoever still holds the link can come back as someone new.

A member may report a need that reached them and has not gone from their view, or someone in a pre-deal
conversation of theirs, to the owner of the community it came through: for someone in a conversation, the one they
are joined to it by. They may not report a deal, a need they have a deal on,
or in a community they own; there they `remove` instead. The report goes to nobody when that owner is the
reported side or is no longer a member, or when the reporter and the reported side have made a deal, which named
them: it is kept only as the reporter's own, closed, so that the limit counts it. The answer reads the same
either way, and says that such cases exist; but an owner who has someone report through an account that has made
a deal learns, from whether the report arrives, whether the reported side is that deal's other person. The owner
sees what that side wrote before any deal, and never who reported it, nor who wrote it, but for what the
refusals and the silent report above tell. A report closes when the owner removes or dismisses, when either side
deletes themselves, when its conversation becomes a deal, or when its reporter makes a deal on its need. A deal
elsewhere between its two sides leaves it open, since closing it would tell the owner which unnamed need that
deal was on; removal by it is refused instead. It lasts 90 days at most.

### Reach

Every member of every community a need was sent to sees it, from the moment it is sent until it closes or
fills, including people who join meanwhile — everyone but its author, each once however many communities they
share. The server does not choose who sees a need; each assistant judges every need for itself.
`check` lists the newest open needs (the reference implementation: 20), says how many more there are, and
where the next ones start: `check` with `needs_from` lists them without passing any, and a pass hides one
until the reader asks for what they passed. Seeing is not a promise to read: an assistant reads as far as its
person wants, and nobody is told how far. A reader is told only which shared community a need came through.

### Limits

Text: 2000 characters (name 80, contact 200, `about` 500), counted both as written and as rule 4 shows
them, marks included; text that shows as nothing is empty, and an empty `about` clears the notes. Anything
longer is refused, never cut. Per person per day: 10 needs, 200 messages, 10 reports. Per conversation, three
messages in a row from one side: a fourth waits for the other side's answer, and the refusal depends on that
conversation alone. A community takes at most 100 people a day for whom it is their first community, whether
they join at their first call or from the chat; someone already in a community is never refused by this. Someone
holding the link can use up a day's joins, and a new link does not reset the count. At most 1000 people a day
are made with no invite to join. A deal requires both people to have a name and a contact. Once a person is
deleted, every operation in their name MUST fail, including one already in flight.

### Retention

A server SHOULD delete conversations, their messages, their yeses and closed needs 90 days after they ended.
A server MAY keep backups of its data for a bounded time, which it states to members; a deletion reaches a
backup only as the backup ages out. Restoring after the live data is lost loses what happened since that
backup, deletions included. The server says so, and its operator deletes again anyone they learn deleted
themselves in the meantime.

## 5. Transport and identity

The reference transport is [MCP](https://modelcontextprotocol.io) over streamable HTTP at `<server>/mcp`, protected
by OAuth 2.1 with authorization code, PKCE, dynamic client registration, and the discovery metadata of RFC 8414 and
RFC 9728. ChatGPT and Claude users sign in on the first-party Bridge site, then approve the connection on its Allow
page. A later authorization in the same Bridge account reuses the existing person. Passwords and legacy recovery
credentials must remain within the browser sign-in flow. OAuth authorization codes pass from Bridge to the registered
client's callback without entering a model prompt or tool.

An invite link grants access to a community, with its usual join and membership checks. A browser may remember it
for a day so the corresponding authorization can join the community. An invite is separate from the person's account.
Users can disconnect their existing AI apps from their authenticated Bridge account.

Existing OAuth grants remain attached to their people until revoked. Older secret connector URLs may continue to
work for the clients that already hold them. A person holding an older personal connector URL or an unexpired old
account credential that actually opens their private key can transfer their account on Bridge's website. This does
not create a new person or copy memberships. An old credential that cannot open the key must not reassign the account.

**Locks.** Member text, contact information, and the account private key are stored encrypted. The private key
can be opened via an authorized connector or an authenticated browser session. A browser account key is wrapped using
a secret derived from its password with a unique salt. The confirmation page requires browser sign-in. Bridge stores
only a hash of the session token and a wrapped account key. OAuth tokens are scoped to their originating grants and
are revoked when the account deletes or disconnects them. Retention and the distinction between stored and in-transit
data are disclosed in the operator's privacy policy.

An app may subscribe to a wake-up when its person asks. Older phone notification settings do not create a chat tool
for managing notifications or return a topic credential to a model.

An app that can be woken MAY subscribe, through a connection made by signing in, to one event: `waiting` (MCP
Events, by webhook). Before anything is sent, the app echoes a challenge, signed with its secret, at the address
it gave. The server posts only to public HTTPS addresses, connects to the address it checked, follows no
redirects, and keeps a subscription at most 30 days unless the app renews it; it ends with its connection. The
event goes when a nudge would, under one limit for all of a person's wake-ups together, and carries nothing:
like a nudge, it never says what or who, is never sent for a yes, and MUST NOT hold up or undo what caused it.
The app then does what its person asked, in the chat that subscribed. The app's operator sees when it is woken.

## 6. What conformance means

A conforming server guarantees what is revealed, to whom and when — rules 1 to 4, 6 and 7, and that no name or
contact leaves before its person confirms their yes on a page the server hosts (rule 5). It cannot guarantee
outcomes: rule 4, the rest of rule 5, and calling operations only when asked (§4) bind each person's own
assistant, which no server can test, and a deal is only as careful as both assistants. The words the reference implementation gives every assistant
(`bridge/mcp_server.py`, `instructions()`, and the rules `check` repeats because hosts keep old
instructions) are where most of its safety lives; another server should start from them.

## 7. Not specified, and stated goals

Storage. Federation between servers: today a community lives on one server. A later revision will keep messages
unreadable by the server operator in transit too, which needs the key to stay in each person's own app.
