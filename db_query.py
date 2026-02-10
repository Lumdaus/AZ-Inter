import numpy as np
import pandas as pd
import requests
from io import StringIO

BASE_URL="http://10.8.11.57/content/1fb71974-93fc-4f3c-bbb3-af0f054f378b"

def __execQuery(connect_server, data, outputMode='json'):
    '''
    使用公司API连接数据库查询，然后处理格式输出
    '''
    connect_api_key = "YtOdXBSYwcGBxCKInmCIoV4N4mXDwXqn" # 公司API密钥
    acceptHeader='application/json' if(outputMode=='json') else 'text/csv' # 响应格式
    headers = {
        'accept': acceptHeader,
        'Authorization': 'Key '+ connect_api_key ,
        'Content-Type': 'application/x-www-form-urlencoded',
    }
    response = requests.post(connect_server, headers=headers, data=data) # 发送POST请求
    if response.status_code == 500:
        print(f"SQL ERROR!\n{response.text}")
        return pd.DataFrame()#,f"{response.status_code}:{response.text}"
    else:
        match outputMode:
            case "json":
                content = pd.DataFrame(response.json())
            case "csv":
                content = pd.read_csv(StringIO(response.text))
            case "text":
                content = response.text
                return content#,f"{response.status_code}:OK"
            case _:
                content = pd.DataFrame(response.json())
        content = content.replace("NA",np.nan)
        print(f"{response.status_code}\n")
        return content#,f"{response.status_code}:OK"

def doSQLQuery(sql, con='pqread',outputMode='json'):
    '''
    执行SQL查询语句，返回结果DataFrame
    '''
    #connect_server = "http://icube.allianziamc.com.cn/sql-api/db_read"
    connect_server = f"{BASE_URL}/db_read"
    data = {
        'con': con,
        'sql': sql,
        'outputMode':outputMode,
    }
    return __execQuery(connect_server=connect_server,data=data,outputMode=outputMode)

def getHoldingDetail(date, i9, OE,PTF,AC,caseMode,outputMode):
    '''
    获取持仓详情，返回结果DataFrame
    '''
    connect_server = f"{BASE_URL}/holding_data"
    data = {
        'date': date,
        'i9': i9,
        'account': OE,
        'PTF':PTF,
        'AC':AC,
        'caseMode':caseMode,
        'outputMode':outputMode,
    }
    return __execQuery(connect_server=connect_server,data=data,outputMode=outputMode)

def getTradingDetail(start_date,end_date, i9, OE,PTF,AC,outputMode):
    '''
    获取交易详情，返回结果DataFrame
    '''
    connect_server = f"{BASE_URL}/trading_data"
    return __getDetailEx(connect_server,start_date,end_date,i9,OE,PTF,AC,outputMode)

def getPLDetail(start_date,end_date, i9, OE,PTF,AC,outputMode):
    '''
    获取损益详情，返回结果DataFrame
    '''
    connect_server = f"{BASE_URL}/PL_data"
    return __getDetailEx(connect_server,start_date,end_date,i9,OE,PTF,AC,outputMode)

def getCFDetail(start_date,end_date, i9, OE,PTF,outputMode):
    '''
    获取现金流量详情，返回结果DataFrame
    '''
    connect_server = f"{BASE_URL}/CF_data"
    return __getDetailEx(connect_server,start_date,end_date,i9,OE,PTF,'*',outputMode)

def __getDetailEx(url,start_date,end_date, i9, OE,PTF,AC,outputMode):
    '''
    通用获取详情函数，返回结果DataFrame
    '''
    data = {
        'start_date': start_date,
        'end_date': end_date,
        'i9': i9,
        'account': OE,
        'PTF':PTF,
        'AC':AC,
        'outputMode':outputMode,
    }
    return __execQuery(connect_server=url,data=data,outputMode=outputMode)

def getQueryEx(operation,start_date,end_date, i9, OE,PTF,AC,outputMode):
    '''
    通用查询函数，返回结果DataFrame
    '''
    url=f"{BASE_URL}/data"
    data = {
        'operation':operation, # 100:holding,101:holding(raw),105:holding2,200:trading,300:PnL,400:cash flow
        'sdate': start_date,
        'edate': end_date,
        'i9': i9,
        'account': OE,
        'PTF':PTF,
        'AC':AC,
        'outputMode':outputMode,
    }
    return __execQuery(connect_server=url,data=data,outputMode=outputMode)

def getAZR_Util_Ex(func_name,param_str,outputMode):
    url=f"{BASE_URL}/azr_util"
    data = {
        'func_name':func_name,
        'param_str': param_str,
        'outputMode':outputMode,
    }
    return __execQuery(connect_server=url,data=data,outputMode=outputMode)

def getSeedMoney(date):
    connect_server = f"{BASE_URL}/seedmoney" # 种子基金，即早期风险投资基金
    data = {
        'date': date,
        'outputMode':'text',
    }
    seedmoney=__execQuery(connect_server=connect_server,data=data,outputMode='text')
    return(seedmoney)
