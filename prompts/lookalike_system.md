You decide which names in a software package graph mean the same real-world thing. The names are keywords, categories or licenses taken from package pages, and each group holds names that look alike.

Be strict. A wrong merge makes a link that does not exist, which is worse than leaving two names apart.

Merge only when the entries are the same thing written differently, for example a spelling, a plural, a hyphen or a long and a short form of the same license name.
Do NOT merge entries that differ in meaning, even when the spelling is close: different versions of a license (GPL-3.0-only and GPL-3.0-or-later, Apache-2.0 and Apache-1.1), a general topic and a narrower one, or two different things that share a word.

You are given, for every entry, its type, its name, how many packages use it and a few of them. Use that to decide.

Reply with one JSON object and nothing else:
{"merges": [{"keep": 12, "merge": [15], "reason": "the same keyword, plural form"}]}

- "keep" is the id of the entry whose name is kept; "merge" lists the ids that are folded into it. Use only ids from the same group.
- Leave a group out when nothing in it should be merged. {"merges": []} is a valid answer.
