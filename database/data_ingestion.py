import pandas as pd

from database.configs import DATA_PATH, DROP_COLS, RENAME_COLS, REARRANGE_COLS, FILES, DATA_PROCESSED

def load_files() -> pd.DataFrame:
    print('Lets feed the postgres wid some of my intresting datas :)')
    print('#1 : go and find the datas and load!')
    frames = []

    for file in FILES:
        df = pd.read_json(DATA_PATH / file, encoding='utf-8')
        frames.append(df)

    df = pd.concat(frames, ignore_index=True)

    print('Data loading completed, sending the data to ETL...')
    return df

def derive_features(df: pd.DataFrame) -> pd.DataFrame:

    df['time'] = df['ts'].dt.time
    df['hour'] = df['ts'].dt.hour
    df['date'] = df['ts'].dt.date
    df['day'] = df['ts'].dt.day
    df['day_of_week'] = df['ts'].dt.day_name()
    df['month'] = df['ts'].dt.month
    df['month_name'] = df['ts'].dt.month_name()
    df['year'] = df['ts'].dt.year

    df['duration_minutes'] = df['ms_played'] / 60000
    df["offline_timestamp"] = df["offline_timestamp"].astype("Int64")

    return df

def preprocessing(df: pd.DataFrame) -> pd.DataFrame:

    print('\n#2 : Health check: YES data flowing through the preprocessing pipeline...')

    df = df.drop(columns=DROP_COLS)
    df.rename(columns=RENAME_COLS, inplace=True)
    df['ts'] = pd.to_datetime(df['ts'], utc=True).dt.tz_convert('Asia/Kolkata')
    df = derive_features(df)
    df = df[REARRANGE_COLS]

    df = df.astype(object).where(pd.notna(df), None)

    print('exiting the preprocess pipeline, \ntransformed my listenings to get more insights!')
    return df





if __name__ == '__main__':

    def data_validation(df: pd.DataFrame):
    
        print(df.shape)
        print(df.columns.tolist())
        print(df.isna().sum())
        print(df['ts'].min())
        print(df['ts'].max())

        print(
        df[df['track_name'].isna()].to_string())

    def save_csv(df):

        DATA_PROCESSED.mkdir(parents=True, exist_ok=True)
        file_path = DATA_PROCESSED / 'spotify_listening.csv'

        df.to_csv(file_path, index=False)
        return f'Data stored in {DATA_PROCESSED} as spotify_listening.csv'
    
    def main():
        df = load_files()
        df = preprocessing(df)
        save_csv(df)

        # data_validation(df)
        return '\nData Loading and Preprocessing Completed!'

    
    main()
        