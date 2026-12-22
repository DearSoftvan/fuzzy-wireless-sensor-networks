"""Read-only round snapshots from the actual WSN engines (not a second simulator).
Links represent attempted hops; success on a member hop is not end-to-end delivery.
Round roles describe participation before communication; energy is after communication.
"""
import leach_simulation as leach
import fuzzy_leach_simulation as fuzzy


def simulate_trace(mode, count=100, side=100., rounds=150, p=.05, seed=42, mobile=True, steps=100):
    if mode not in ('leach', 'fuzzy_leach', 'fuzzy_sleep'):
        raise ValueError('Unknown simulation mode')
    frames = []

    def capture(row, nodes, active, heads, events, before, scores, sleeps, wake, ratio_in):
        active_ids = set(active)
        head_ids = {n.id for n in heads}
        snapshot = []
        for n in nodes:
            prior = n.energy if before is None else before[n.id]
            score = scores.get(n.id)
            role = ('initial' if row['round'] == 0 else 'dead' if prior <= 0 else
                    'head' if n.id in head_ids else 'member' if n.id in active_ids else 'sleeping')
            snapshot.append(dict(id=n.id, x=n.x, y=n.y, energy=n.energy, before=prior,
                                 role=role, speed=n.speed if mobile else 0., pause=n.pause if mobile else None,
                                 pause_left=n.pause_left if mobile else None,
                                 sleep=sleeps.get(n.id, score[0] if score else None),
                                 mobility=score[1] if score else None, score=score[2] if score else None,
                                 wake_round=wake[n.id]+1 if wake is not None and n.alive else None))
        frames.append(dict(row=dict(row), nodes=snapshot, links=list(events), ratio_in=ratio_in))

    args = (count, side, rounds, p, seed, mobile)
    rows = (leach.simulate(*args, observer=capture) if mode == 'leach' else
            fuzzy.simulate(*args, mode == 'fuzzy_sleep', steps, observer=capture))
    return dict(mode=mode, nodes=count, area=side, rounds=rounds, seed=seed, p=p, mobile=mobile,
                bs=[side/2, side/2], steps=steps, frames=frames, metrics=fuzzy.metrics(rows, rounds))
