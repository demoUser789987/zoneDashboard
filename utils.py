import requests
import pandas as pd
import io
import datetime
from typing import Union

# get access token for graph api
def get_access_token(client_id: Union[str, None], client_secret: Union[str, None], tenant_id: Union[str, None]) -> str:
    token_url = f"https://login.microsoftonline.com/{tenant_id}/oauth2/token"
    token_data = {
        'grant_type': 'client_credentials',
        'client_id': client_id,
        'client_secret': client_secret,
        'resource': 'https://graph.microsoft.com/'
    }
    print(client_id, client_secret,tenant_id)
    token_response = requests.post(token_url, data=token_data)
    token_response.raise_for_status()
    return token_response.json().get('access_token')

# get site id for graph api
def get_site_id(access_token: str) -> str:
    site_url = f"https://graph.microsoft.com/v1.0/sites?search=OMSeniorManagement"
    headers = {
        'Authorization': f'Bearer {access_token}'
    }
    site_response = requests.get(site_url, headers=headers)
    site_response.raise_for_status()
    return site_response.json().get('value')[0].get('id')

# get dataframe using graph api
def get_dataframe(access_token: str, site_id: str, file_path: str, sheet_name: str, head_col: int = 0, tag: str = None, nrows: int = None, start_date: datetime.datetime = None, end_date: datetime.datetime = None, skiprows: int = 0, columns: list = None) -> Union[pd.DataFrame, None]:
    file_url = f"https://graph.microsoft.com/v1.0/sites/{site_id}/drive/root:/{file_path}"
    headers = {
        'Authorization': f'Bearer {access_token}'
    }
    response = requests.get(file_url, headers=headers)
    response.raise_for_status()
    download_url = response.json().get('@microsoft.graph.downloadUrl')

    if download_url:
        file_response = requests.get(download_url, headers=headers)
        file_response.raise_for_status()
        excel_data = io.BytesIO(file_response.content)
        if tag != None:
            if columns:
                dataframe = pd.read_excel(excel_data, sheet_name=sheet_name, engine='openpyxl', header=head_col, skiprows=skiprows, nrows=nrows, usecols=columns)
            else:
                dataframe = pd.read_excel(excel_data, sheet_name=sheet_name, engine='openpyxl', header=head_col, skiprows=skiprows, nrows=nrows, usecols=columns)  
        else: 
            if columns:
                    dataframe = pd.read_excel(excel_data, sheet_name=sheet_name, engine='openpyxl', header=head_col, skiprows=range(1, skiprows + 1), nrows=nrows, usecols=columns)
            else:
                    dataframe = pd.read_excel(excel_data, sheet_name=sheet_name, engine='openpyxl', header=head_col, skiprows=range(1, skiprows + 1), nrows=nrows, usecols=columns)
        numeric_columns = dataframe.select_dtypes(include=['number']).columns
        dataframe[numeric_columns] = dataframe[numeric_columns].fillna(0)
        if "S.No." in dataframe.columns.to_list():
                dataframe.pop('S.No.')
        if (start_date != None) & (end_date != None):
            dataframe.rename(columns={dataframe.columns[0]: 'Date'}, inplace=True)
            index_names = dataframe[dataframe['Date'] == datetime.time(0, 0, 0)].index
            dataframe.drop(index_names, inplace=True)
            dataframe.dropna(subset=['Date'], inplace=True)
            for index, row in dataframe.iterrows():
                if not isinstance(row['Date'], (pd.Timestamp, datetime.datetime)):
                        dataframe.drop(index, inplace=True)
            dataframe['Date'] = pd.to_datetime(dataframe['Date'], errors='coerce')
            dataframe = dataframe[(pd.to_datetime(dataframe['Date']).dt.date >= start_date.date()) & (pd.to_datetime(dataframe['Date']).dt.date <= end_date.date())]
        return dataframe
    else:
        print("Download URL not found")
        return None
 