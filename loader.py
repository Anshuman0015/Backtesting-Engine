import pandas as pd  
import numpy as np 
from pandas.api.types import is_numeric_dtype 

REQUIRED = ["index", "open", "close", "high", "low", "volume"]
PRICE_COLS = ['open', 'close', 'high', 'low']

def load_bar(path:str) -> pd.DataFrame:
    data = pd.read_csv(path)

    if data.empty:
        raise ValueError("No rows in data.")

    data.columns = [c.strip().lower() for c in data.columns]    

    if "index" not in data.columns:
        data.insert(0, "index", range(len(data)))

    missing = {"open","close"} - set(data.columns)                         
    if missing:
        raise ValueError(f"Missing columns {sorted(missing)}") 

    provided = [c for c in REQUIRED if c in data.columns]
    for c in ["high", "low", "volume"]:
        if c not in data.columns:
            data[c] = np.nan

    data = data[REQUIRED]         

    non_nums = [c for c in provided if not is_numeric_dtype(data[c])]
    if non_nums:
        raise TypeError(f"Non-numeric values in {non_nums}.")

    if not data["index"].diff().iloc[1:].eq(1).all():
        raise ValueError("Index must be consecutive.")

    bad = data[provided].isna().any(axis=1)
    bad |= ~np.isfinite(data[provided]).all(axis=1) 
    prices = [c for c in PRICE_COLS if c in provided]
    bad |= (data[prices] <= 0).any(axis=1)
    bad |= (data[['index']] < 0).any(axis=1)
    if "volume" in provided:
        bad |= (data[['volume']] < 0).any(axis=1)
    if "high" in provided:
        bad |= data['high'] < data[['open','close']].max(axis=1)
    if "low" in provided:
        bad |= data['low'] > data[['open','close']].min(axis=1)
    bad |= (data['index']%1 != 0)
    if bad.any():
        raise ValueError(f"Inconsistent data found in {(data.index[bad]+2).tolist()}. (negative or null prices, values violating high or low or index, etc.)")

    if not (data["index"].is_monotonic_increasing and data["index"].is_unique):
        raise ValueError("index must be strictly increasing")

    return data