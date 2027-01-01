# Integrated maintenance review · synthetic only

Base: `17d32c9187f6be665b53803ffea2ff8f782b6ea6`

| Candidate | Exact source head |
| --- | --- |
| #8 jQuery | `8c42cd7be2c07eda994d573579caf9e45106b31f` |
| #9 pypdf | `dbba654a2eacda96ff6da5ad4fd3d6a663c238a5` |
| #10 Werkzeug | `a7480589a593e12ec520cab2c5057300d22bdb44` |

The integration tree reuses all 30 disjoint source blobs byte for byte. The only shared path was the security workflow. Its combined matrix exercises both PDF backends and both HTTP stacks and retains both specialized test suites. The browser workflow exercises the fully maintained pair with jQuery 3.6.3. No deployment workflow or private data is included.

The combined dependency set retains typing_extensions 4.16.0 from #7. The isolated #9 lock has 4.15.0; the integration selects only its pypdf wheel, which requires typing_extensions >=4 on Python 3.10, and checks the pinned result at runtime.
