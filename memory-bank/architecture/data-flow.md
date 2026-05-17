# Data Flow

```
User Code → SDK (decorators) → Tracer → BatchSpanProcessor → StorageExporter → SQLiteBackend
                                                                  ↓
                                                    ReplayEngine (on demand)
```
