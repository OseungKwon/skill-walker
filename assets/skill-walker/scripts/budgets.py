"""Shared per-case ceilings; unverifiable accounting cannot authorize promotion."""
from __future__ import annotations
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class Budget:
    timeout_sec: int = 120
    max_input_tokens: int = 32000
    max_output_tokens: int = 4096
    max_tool_calls: int = 8
    max_model_calls: int = 1
    max_output_bytes: int = 262144

    @classmethod
    def from_meta(cls, meta):
        raw = meta.get('budget', {})
        if not isinstance(raw, dict):
            raise ValueError('budget must be a mapping')
        values = {}
        for key, default in asdict(cls()).items():
            original = raw.get(key, meta.get('timeout_sec', default) if key == 'timeout_sec' else default)
            if isinstance(original, bool) or isinstance(original, float):
                raise ValueError(f'Invalid budget {key}')
            value = int(original)
            if value < (0 if key == 'max_tool_calls' else 1):
                raise ValueError(f'Invalid budget {key}')
            values[key] = value
        return cls(**values)

    def check(self, usage, latency, output):
        reasons = []
        if usage.get('estimated', True):
            reasons.append('Token usage is estimated')
        for field in ('input_tokens', 'output_tokens', 'tool_calls', 'model_calls'):
            value = usage.get(field)
            cap = getattr(self, 'max_'+field)
            if type(value) is not int or value < 0:
                reasons.append(f'Unverified {field}')
            elif value > cap:
                reasons.append(f'{field} exceeds {cap}')
        if latency > self.timeout_sec:
            reasons.append('Time budget exceeded')
        if len(output.encode('utf-8')) > self.max_output_bytes:
            reasons.append('Output byte budget exceeded')
        return {'verified': not reasons, 'limits': asdict(self), 'reasons': reasons}
