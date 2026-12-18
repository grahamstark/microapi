# Putting a model behind microapi

`tools/toy_server.py` is a complete, if tiny, implementation of the spec, in about 450 lines
of Python using only the standard library. Read it alongside this guide.

## The smallest useful server

1. **Choose an edition and its subsystems.** If your model already has parameter structures
   (structs, classes, records), make each one a subsystem as it stands. Writing new structures
   only for the API makes extra work every time the model changes.
2. **Write or generate a description for each subsystem.** Only `kind`, `key` and `type` are
   required. Labels, limits and defaults make for better forms.
3. **Store sets.** Do the following, in order:
   1. validate against the description, collecting **every** error;
   2. fill in defaults;
   3. put the values in normal form ([conventions](conventions.md#ids));
   4. compute the content id;
   5. store the set if it's new.

   Return 201 for a new set, and 200 for one that already existed.
4. **Accept runs.** Do the following, in order:
   1. resolve names to set ids;
   2. fill in defaults;
   3. compute the run's content id;
   4. return the existing run with 200, or queue a new one and return it with 202.
5. **Report status.** At least `pending`, `running`, `succeeded` and `failed`, with a short,
   safe `error` on failure.
6. **Serve outputs** from a catalogue, in at least one format each.
7. **If runs need a base**, make a subsystem covering the whole system (it may be large) and
   name it in the edition's `scenarios.base_subsystem`. Offer its sets as named sets, such as
   current law. Clients normally refer to bases by name and never fetch their values.

Then run the conformance tests:

```sh
pytest conformance --server http://localhost:8080 --model yourmodel --runs
```

## Then, as needed

Add these capabilities, and declare each one in the edition's `capabilities`:

* `named_sets`: current law and other ready-made sets;
* `changes`: differences between two sets, worked out on the server;
* `progress`: phases and fractions done;
* `cancel`;
* `bundle`: everything from a run as a zip file.

## Things to get right

* **Ids:** check your canonical JSON and UUIDv5 code against `conformance/vectors/ids.json`.
  A server that gets these wrong still works, but its ids won't match other servers' ids.
* **Errors:**
  * use `application/problem+json`, with every validation error listed;
  * never put stack traces in responses.
* **Versions:** put the model's code and data versions in each run. A new version must give a
  new run id, so results computed with old code are never returned as current.
* **Help text:** if you produce help text, remember that clients render it as Markdown with
  raw HTML disabled.
