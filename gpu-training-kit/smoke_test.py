"""Generate EXPLICIT synthetic data, exercise training and rejection of leakage."""
import subprocess
import sys
import tempfile
from pathlib import Path
import numpy as np
import pandas as pd
from train import STATIC, validate


def main():
    rng = np.random.default_rng(42)
    frames = []
    for k, split in enumerate(['train', 'val', 'test']):
        n = 64
        frame = pd.DataFrame({f'rain_h{i:03}': rng.gamma(2, 2, n) for i in range(1, 169)})
        for c in STATIC:
            frame[c] = rng.uniform(1, 20, n)
        frame['bulk_density_g_cm3'] = rng.uniform(.5, 1.7, n)
        frame['label'] = np.arange(n) % 2
        frame['sample_id'] = [f'{split}_{i}' for i in range(n)]
        frame['unit_id'] = frame.sample_id
        frame['storm_id'] = [f'{split}_storm_{i//8}' for i in range(n)]
        frame['spatial_block'] = split
        frame['issue_time'] = f'202{3+k}-09-15T00:00:00Z'
        frame['available_at'] = f'202{3+k}-09-14T23:59:00Z'
        frame['forecast_available_at'] = frame.available_at
        frame['split'] = split
        frame['synthetic'] = True
        frames.append(frame)
    df = pd.concat(frames, ignore_index=True)
    validate(df)
    for column, value in [('rain_h001', np.nan), ('clay_pct', -9999), ('forecast_available_at', '2030-01-01T00:00:00Z'),
                          ('storm_id', frames[0].storm_id.iloc[0])]:
        bad = df.copy()
        bad.loc[64, column] = value
        try:
            validate(bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f'Failed to reject invalid {column}')
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp)
        df.to_csv(path / 'synthetic.csv', index=False)
        subprocess.run([sys.executable, str(Path(__file__).with_name('train.py')),
                        '--data', str(path / 'synthetic.csv'), '--out', str(path / 'run'),
                        '--epochs', '2', '--cpu', '--smoke'], check=True)
        assert (path / 'run' / 'metrics.json').is_file()
    print('PASS: synthetic CPU training + missing data / future data / storm leakage rejection.')


if __name__ == '__main__':
    main()
