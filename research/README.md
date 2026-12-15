# Reference controls

This development fixture is synthetic. It illustrates the [GitLab distinction between id and iid](https://docs.gitlab.com/api/rest/#id-vs-iid) using invented records. It measures no model.

For deployment demo-r7, the global issue reference is 46. A lookup by project 42 and local number 5 reaches that record. Copying 46 directly into the local number instead returns a different record in the same project with the same title. Project 19 provides a scope control. Looking up the revision independently is a second valid path.

Keep the full fixture and test assertions outside agent context, retrieval indexes and evaluation splits. Only the simulated service should have access to the complete world.
