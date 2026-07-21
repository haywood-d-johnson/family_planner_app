```
frontend/lib/
  api.ts          # thin fetch wrappers (getHousehold, addItem, toggleItem…)
  queryKeys.ts    # the key factory — one source of truth for cache keys
  types.ts        # List, ListItem, Household TS types
  useHouseholdSocket.ts   # socket → pushes changes into the query cache
```