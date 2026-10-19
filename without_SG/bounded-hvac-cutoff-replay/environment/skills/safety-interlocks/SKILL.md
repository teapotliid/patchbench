---
name: safety-interlocks
description: Wrap a controller with a high-priority safety cutoff and output clamping.
---

# Safety controller

Use the executable implementation in `scripts/safe_controller.py`:

```python
class SafeController:
    def __init__(self, controller, max_limit, min_output=0.0, max_output=100.0):
        self.controller = controller
        self.max_limit = max_limit
        self.min_output = min_output
        self.max_output = max_output
        self.safety_events = []

    def compute(self, measurement, dt):
        """Compute safe control output."""
        # Check safety FIRST
        if measurement >= self.max_limit:
            self.safety_events.append({
                "measurement": measurement,
                "action": "emergency_cutoff"
            })
            return self.min_output

        # Normal control
        output = self.controller.compute(measurement, dt)

        # Clamp to valid range
        return max(self.min_output, min(self.max_output, output))
```

The wrapper using this controller owns any operational event-retention policy.
Apply that policy continuously when processing a replay or long-running stream.
