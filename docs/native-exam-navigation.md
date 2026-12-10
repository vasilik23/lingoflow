# Polish B1 exam in native navigation

The Expo source shows the B1 exam tab only after the scoped Today response
confirms the Polish course. Spanish keeps Today, Learn and Practice. Package
courses keep their existing Today-only navigation. An older response without
an explicit course, a pending refresh or a failed request cannot enable the tab.

Profile offers the course selector whenever the server advertises multiple courses. Both the on-screen and Android Back
actions wait for that save to settle, and Today checks the active course again
on return. The Polish B1 exercises, results and web navigation are unchanged.

Device smoke check for the next native build: open Polish B1 and return from
an exercise; switch to Spanish in Profile and check the tab is absent;
switch back to Polish and check it reappears. Repeat with a slow connection.
