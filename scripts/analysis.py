import pandas as pd
import matplotlib.pyplot as plt
import os

INPUT_PATH = os.path.join('data', 'cleaned_responses.csv')  # output of clean_data.py

def load(df_path=INPUT_PATH):
    if not os.path.exists(df_path):
        raise FileNotFoundError(f'Expected cleaned data at {df_path}. Run scripts/clean_data.py first.')
    return pd.read_csv(df_path)

def show_basic_stats(df):
    print('Total responses:', len(df))
    if 'Gender' in df.columns:
        print('\nResponses by Gender:\n', df['Gender'].value_counts())
    if 'Age group' in df.columns:
        print('\nResponses by Age group:\n', df['Age group'].value_counts())
    if 'Mode of payment' in df.columns:
        print('\nMode of payment counts:\n', df['Mode of payment'].value_counts())

def plot_responses_by_parish(df):
    if 'Congregation (if Githunguri)' in df.columns:
        counts = df['Congregation (if Githunguri)'].value_counts().head(20)
        counts.plot(kind='bar', figsize=(10,5))
        plt.title('Top Congregations by Response Count')
        plt.tight_layout()
        plt.show()
    else:
        print('No congregation column found.')

def main():
    df = load()
    show_basic_stats(df)
    plot_responses_by_parish(df)
    # More analyses can be added here.

if __name__ == '__main__':
    main()
