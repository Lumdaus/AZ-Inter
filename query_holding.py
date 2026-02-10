import numpy as np
import pandas as pd
import db_query

def doHoldingDataProcess(date,i9,account,PTF,AC,outputMode='json'):
    stock2=pd.DataFrame()
    fund1=pd.DataFrame()
    obligor1=pd.DataFrame()
    privateloan1=pd.DataFrame()
    industry1=pd.DataFrame()
    city1=pd.DataFrame()
    holding_data = db_query.getQueryEx('101',date,date,i9,account,PTF,AC,outputMode)
    if len(holding_data)==0:
        holding_data=pd.DataFrame()
        unfound_data=pd.DataFrame()
    else:
        obligor_AC_Notional_list=['Enterprise Bond','Debt Plan - Infra','Corporate Bond',
                                'Debt Plan - RE','Trust','CD','Debt Plan','Negotiated Deposit',
                                'Term Deposit','Call Deposit','Exchangable Bond','SCP','Convertible Bond','MTN']
        AC_Fund_list=['Stock Fund','Bond Fund','Mixed Fund']
        AC_Greater_Fund_list=['Stock Fund','Bond Fund','Mixed Fund','IAMP-Bond','IAMP-Stock','IAMP-Mixed','BFP-Bond','BFP-Stock','BFP-Mixed','MMF','IAMP-MMP','BFP-MMP']
        
        obligor_AC_list=obligor_AC_Notional_list+['Stock']
            
        unfound_data = holding_data[['SEC_NAME','AC','分类','最终偿债人', '适用评级', 'SW行业', 'Wind Code', '注册省', '注册市']]
        u1 = ((unfound_data['AC']=='Stock') | (unfound_data['AC'].isin(AC_Fund_list))) & (unfound_data['分类'].isna())
        u2 = unfound_data['AC'].isin(obligor_AC_Notional_list) & (unfound_data['适用评级'].isna())
        unfound_data = unfound_data[u1 | u2]
        #如(AC='Stock',or AC isin AC_Fund_list),且分类为空；或者AC在obligor_AC_list中，且适用评级为空，输出到缺省unfound_data
        unfound_data = unfound_data.drop_duplicates()
        if((account=='AZCL')|(account=='ONECHINA')|(account=='IAMC')|(account=='AZCH')):#只有AZCL或ONECHINA需要计算mandate限额指标
            stock = holding_data[holding_data['AC'] == 'Stock']
            if len(stock)==0:
                stock2 = pd.DataFrame()
            else:
                stock.loc[stock['st_exemption']==1,['资产占账户比','股票占权益比','GA','AV_MV_LC']]=np.nan
                aem = stock[['SEC_NAME','AV_MV_LC']].groupby(['SEC_NAME']).sum()
                aem_AUM = stock['account_eq_MV'].drop_duplicates().sum()
                aem = aem/aem_AUM
                aem = aem.rename(columns={'AV_MV_LC':'资产占总权益比'})

                stock2 = stock.pivot_table(index=['SEC_NAME'],columns=['MD_PTF'],values=['股票占权益比'], aggfunc = 'sum')
                stock2 = stock2['股票占权益比']
                stock3 = stock[['SEC_NAME','GA']].groupby(['SEC_NAME']).sum()
                stock2 = stock2.merge(aem,left_index=True,right_index=True)
                stock2 = stock2.merge(stock3,left_index=True,right_index=True)
                stock2.sort_values(by='GA', ascending=False, inplace=True)
                stock2.insert(0,'GA', stock2.pop('GA'))

            #AC_Greater_Fund_list=['Stock Fund','Bond Fund','Mixed Fund','IAMP-Bond','IAMP-Stock','IAMP-Mixed','BFP-Bond','BFP-Stock','BFP-Mixed','MMF','IAMP-MMP','BFP-MMP']
            fund = holding_data[(holding_data['AC'].isin(AC_Greater_Fund_list) )]
            if len(fund)==0:
                fund1= pd.DataFrame()
            else:
                fund1 = fund[['SEC_NAME','AC','分类','AMP_MGR']]
                fund1 = fund1.drop_duplicates()
                fund1 = fund1.set_index('SEC_NAME')
                fund2 = fund.pivot_table(index=['SEC_NAME'],columns=['MD_PTF'],values=['资产占账户比'], aggfunc = 'sum')
                fund2 = fund2['资产占账户比']
                fund3 = fund[['SEC_NAME','GA']].groupby(['SEC_NAME']).sum()
                fund1 = fund1.merge(fund2,left_index=True,right_index=True)
                fund1 = fund1.merge(fund3,left_index=True,right_index=True)
                fund1.sort_values(by='GA', ascending=False, inplace=True)
                fund1.insert(3,'GA', fund1.pop('GA'))
            
            obligor = holding_data[~(holding_data['最终偿债人'].isna())]
            obligor = obligor[obligor['AC'].isin(obligor_AC_list)]
            if len(obligor)==0:
                obligor1 = pd.DataFrame()
            else:
                obligor.loc[obligor['ob_exemption']==1,['资产占账户比','股票占权益比','GA','AV_MV_LC']]=np.nan
                obligor1 = obligor[['最终偿债人','适用评级']].copy()
                obligor1.loc[obligor1['适用评级'].isna(), '适用评级'] = 'NR'
                credit_score_table = [
                    ['ER',0],
                    ['AAA',0.035], ['AA+',0.054], ['AA',0.571], ['AA-',0.635],
                    ['A+',1.11],['A',1.25],['A-',1.457],
                    ['BBB+',1.563],['BBB',1.981],['BBB-',2.424],
                    ['BB+',5.499],['BB',6.92],['BB-',9.919],
                    ['B+',14.821],['B',21.205],['B-',26.61],
                    ['CCC',37.072],['CC',51.584],['C',80.289],
                    ['NR',50]
                ]
                credit_score_table = pd.DataFrame(credit_score_table, columns=['适用评级','信用得分'])
                obligor1 = obligor1.merge(credit_score_table, on='适用评级', how='left')
                obligor1 = obligor1.drop_duplicates()
                obligor1 = obligor1.set_index('最终偿债人')
                obligor1 = obligor1[~(obligor1['适用评级']=='ER')]
                obligor2 = obligor.pivot_table(index=['最终偿债人'],columns=['MD_PTF'],values=['资产占账户比'], aggfunc = 'sum')
                obligor2 = obligor2['资产占账户比']
                obligor3 = obligor[['最终偿债人','GA']].groupby(['最终偿债人']).sum()
                obligor1 = obligor1.merge(obligor2,left_index=True,right_index=True)
                obligor1 = obligor1.merge(obligor3,left_index=True,right_index=True)
                obligor1.sort_values(by='GA', ascending=False, inplace=True)
                obligor1.insert(2,'GA', obligor1.pop('GA'))
                
            AC_privateloan_list = ['Debt Plan - Infra','Debt Plan - RE','Trust','Debt Plan']
            privateloan = holding_data[holding_data['AC'].isin(AC_privateloan_list)]
            if len(privateloan)==0:
                privateloan1 = pd.DataFrame()
            else:
                privateloan.loc[privateloan['pl_exemption']==1,['资产占账户比','股票占权益比','GA','AV_MV_LC']]=np.nan   
                privateloan1 = privateloan.pivot_table(index=['SEC_NAME'],columns=['MD_PTF'],values=['资产占账户比'], aggfunc = 'sum')
                privateloan1 = privateloan1['资产占账户比']
                privateloan2 = privateloan[['SEC_NAME','GA']].groupby(['SEC_NAME']).sum()
                privateloan1 = privateloan1.merge(privateloan2,left_index=True,right_index=True)
                privateloan3 = privateloan[['SEC_NAME','适用评级']]
                privateloan3 = privateloan3.drop_duplicates()
                privateloan3 = privateloan3.merge(credit_score_table, on='适用评级', how='left')
                privateloan1 = privateloan1.merge(privateloan3,on='SEC_NAME',how='left')
                privateloan1 = privateloan1.set_index('SEC_NAME')
                privateloan1.insert(0, '适用评级', privateloan1.pop('适用评级')) 
                privateloan1.insert(1, '信用得分', privateloan1.pop('信用得分')) 
                privateloan1.sort_values(by='GA', ascending=False, inplace=True)
                privateloan1.insert(2,'GA', privateloan1.pop('GA'))
            
            industry = holding_data[~((holding_data['SW行业'].isna())|(holding_data['SW行业']==0))]
            industry = industry[industry['AC'].isin(obligor_AC_list)]
            if len(industry)==0:
                industry1=pd.DataFrame()
            else:
                industry1 = industry.pivot_table(index=['SW行业'],columns=['MD_PTF'],values=['资产占账户比'], aggfunc = 'sum')
                industry1 = industry1['资产占账户比']
                industry2 = industry[['SW行业','GA']].groupby(['SW行业']).sum()
                industry1 = industry1.merge(industry2,left_index=True,right_index=True)
                industry1.loc['金融'] = industry1.loc['银行'] if '银行' in industry1.index else 0 + industry1.loc['非银金融'] if '非银金融' in industry1.index else 0
                industry1.sort_values(by='GA', ascending=False, inplace=True)
                industry1.insert(0,'GA', industry1.pop('GA'))

            city = holding_data[~((holding_data['注册市'].isna())|(holding_data['注册市']==0))]
            city = city[city['AC'].isin(obligor_AC_list)]
            if len(city)==0:
                city1=pd.DataFrame()
            else:
                city1 = city.pivot_table(index=['注册市'],columns=['MD_PTF'],values=['资产占账户比'], aggfunc = 'sum')
                city1 = city1['资产占账户比']
                city2 = city[['注册市','GA']].groupby(['注册市']).sum()
                city1 = city1.merge(city2,left_index=True,right_index=True)
                city1.sort_values(by='GA', ascending=False, inplace=True)
                city1.insert(0,'GA', city1.pop('GA')) 
        
        holding_data = holding_data.rename(columns={
             'QTY':'数量','REF_DATE': '日期','IAS': '会计分类','COST_LC':'成本','AMORTIZED_LC':'折溢价',
             'IMPAIRED_LC':'减值准备','UGL_LC':'未实现损益','ACCRUED_LC':'应计利息','TENOR':'剩余期限(年)',
             'AV_MV_LC':'市值(全价)','AV_BV_LC':'账面价值(全价)','PTF_CODE':'账户代码','SEC_CODE':'证券代码',
             'MARKET':'市场','ISSUE_DATE':'发行日期','MTY_DATE':'到期日期','AC':'资产类别','SEC_NAME':'证券名称',
             'ISSUER':'发行人(融资人)','AMP_MGR':'产品管理人','AC_CN':'资产类别(CN)','IS_LIAB':'是否负债',
             'YTM_AC':'到期收益率(摊余成本)','YTM':'到期收益率(账面价值)','DUR_MAC':'麦考利久期(账面价值)',
             'DUR_MOD':'修正久期(账面价值)','MD_PTF':'Mandate账户','SAA_PTF':'SAA账户','国内评级':'外部评级',
             }) 
        holding_data = holding_data[[
             '日期',	'资产类别',	'证券名称',	'会计分类',	'数量',	'成本',	'折溢价',	'减值准备',	'未实现损益',	
             '应计利息',	'剩余期限(年)',	'市值(全价)',	'账面价值(全价)',	'账户代码',	'证券代码',	'市场',
             '发行日期',	'到期日期',	'发行人(融资人)',	'产品管理人',	'资产类别(CN)',	'是否负债',	'到期收益率(摊余成本)',
             '到期收益率(账面价值)',	'麦考利久期(账面价值)',	'修正久期(账面价值)',	'Mandate账户',	'SAA账户',	'分类',	
             'SW行业',	'最终偿债人',	'适用评级',	'Wind Code',	'注册省',	'注册市',	'内部评级', '外部评级','账户类别',
             #'ob_exemption','st_exemption','pl_exemption'
             #'RTG_ISSUER_INT','RTG_ISSUER_EXT','RTG_GUA_INT','RTG_GUA_EXT',
         ]]
    return holding_data,unfound_data,stock2,fund1,obligor1,privateloan1,industry1,city1

def doHoldingDataProcessLite(date,i9,account,PTF,AC,outputMode='json'):
    holding_data = db_query.getQueryEx('102',date,date,i9,account,PTF,AC,outputMode)
    #holding_data = db_query.getHoldingDetail(date,i9,account,PTF,AC,0,outputMode)
    if len(holding_data)==0:
        unfound_data=pd.DataFrame()
    else:
        obligor_AC_Notional_list=['Enterprise Bond','Debt Plan - Infra','Corporate Bond',
                                'Debt Plan - RE','Trust','CD','Debt Plan','Negotiated Deposit',
                                'Term Deposit','Call Deposit','Exchangable Bond','SCP','Convertible Bond','MTN']
        AC_Fund_list=['Stock Fund','Bond Fund','Mixed Fund']
        
        unfound_data = holding_data[['证券名称','资产类别','分类','最终偿债人', '适用评级', 'SW行业', 'Wind Code', '注册省', '注册市']]
        u1 = ((unfound_data['资产类别']=='Stock') | (unfound_data['资产类别'].isin(AC_Fund_list))) & (unfound_data['分类'].isna())
        u2 = unfound_data['资产类别'].isin(obligor_AC_Notional_list) & (unfound_data['适用评级'].isna())
        unfound_data = unfound_data[u1 | u2]
        #如(AC='Stock',or AC isin AC_Fund_list),且分类为空；或者AC在obligor_AC_list中，且适用评级为空，输出到缺省unfound_data
        unfound_data = unfound_data.drop_duplicates()
    return holding_data,unfound_data

def doDataProcess(operation,start_date,end_date,i9,account,PTF,AC,outputMode='json'):
    data = db_query.getQueryEx(operation,start_date,end_date,i9,account,PTF,AC,outputMode)
    return data

def doAZR_Util_Query(func_name,param_str,outputMode='json'):
    data = db_query.getAZR_Util_Ex(func_name,param_str,outputMode)
    return data

def getSeedFundAUM(date):
    return db_query.getSeedMoney(date)