import random
import string
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Dict, Any

import pandas as pd
from faker import Faker


class DemoDataGenerator:
    """模拟财务数据生成器"""

    BANK_NAMES = [
        '中国工商银行', '中国建设银行', '中国农业银行', '中国银行',
        '交通银行', '招商银行', '中信银行', '中国光大银行',
        '华夏银行', '中国民生银行', '广东发展银行', '平安银行',
        '兴业银行', '上海浦东发展银行'
    ]

    TRANSACTION_TYPES = ['收入', '支出', '转账', '退款', '扣款']
    CURRENCIES = ['CNY', 'USD', 'EUR', 'GBP', 'JPY']

    def __init__(self, locale: str = 'zh_CN'):
        self.fake = Faker(locale)
        self.fake.seed_instance(12345)
        random.seed(12345)

    def generate_bank_account(self) -> str:
        """生成模拟银行账号（16-19位数字）"""
        length = random.choice([16, 17, 18, 19])
        return ''.join(random.choices(string.digits, k=length))

    def generate_id_card(self) -> str:
        """生成模拟身份证号（18位）"""
        area_codes = [
            '110101', '110105', '310101', '310104',
            '440103', '440304', '330102', '320102'
        ]
        area_code = random.choice(area_codes)
        
        start_date = datetime(1960, 1, 1)
        end_date = datetime(2005, 12, 31)
        birth_date = start_date + timedelta(days=random.randint(0, (end_date - start_date).days))
        birth_str = birth_date.strftime('%Y%m%d')
        
        sequence = str(random.randint(1, 999)).zfill(3)
        
        id_17 = area_code + birth_str + sequence
        
        weights = [7, 9, 10, 5, 8, 4, 2, 1, 6, 3, 7, 9, 10, 5, 8, 4, 2]
        check_codes = ['1', '0', 'X', '9', '8', '7', '6', '5', '4', '3', '2']
        
        total = sum(int(id_17[i]) * weights[i] for i in range(17))
        check_code = check_codes[total % 11]
        
        return id_17 + check_code

    def generate_phone(self) -> str:
        """生成模拟手机号（11位）"""
        prefixes = ['130', '131', '132', '133', '134', '135', '136', '137', '138', '139',
                    '150', '151', '152', '153', '155', '156', '157', '158', '159',
                    '180', '181', '182', '183', '184', '185', '186', '187', '188', '189']
        prefix = random.choice(prefixes)
        suffix = ''.join(random.choices(string.digits, k=8))
        return prefix + suffix

    def generate_address(self) -> str:
        """生成模拟详细地址"""
        provinces = ['北京市', '上海市', '广东省', '浙江省', '江苏省', '山东省', '四川省', '湖北省']
        cities = ['朝阳区', '海淀区', '浦东新区', '南山区', '西湖区', '鼓楼区', '锦江区', '武昌区']
        roads = ['建国路', '中山路', '人民路', '解放路', '建设路', '文化路', '科技路', '和平路']
        numbers = ['88号', '168号', '256号', '388号', '518号', '666号', '888号', '999号']
        buildings = ['A座', 'B座', 'C座', '1号楼', '2号楼', '3号楼']
        rooms = ['101室', '203室', '508室', '812室', '1205室', '1506室', '2001室', '2508室']
        
        return (f"{random.choice(provinces)}"
                f"{random.choice(cities)}"
                f"{random.choice(roads)}"
                f"{random.choice(numbers)}"
                f"{random.choice(buildings)}"
                f"{random.choice(rooms)}")

    def generate_financial_record(self, index: int) -> Dict[str, Any]:
        """生成单条财务记录"""
        transaction_date = self.fake.date_between(start_date='-2y', end_date='today')
        amount = round(random.uniform(100.0, 100000.0), 2)
        balance = round(random.uniform(1000.0, 1000000.0), 2)
        
        return {
            '序号': index + 1,
            '交易日期': transaction_date.strftime('%Y-%m-%d'),
            '客户名称': self.fake.name(),
            '身份证号': self.generate_id_card(),
            '手机号': self.generate_phone(),
            '银行账号': self.generate_bank_account(),
            '开户银行': random.choice(self.BANK_NAMES),
            '详细地址': self.generate_address(),
            '交易类型': random.choice(self.TRANSACTION_TYPES),
            '交易金额': amount,
            '币种': random.choice(self.CURRENCIES),
            '账户余额': balance,
            '备注': self.fake.sentence(nb_words=10) if random.random() > 0.3 else ''
        }

    def generate_customer_record(self, index: int) -> Dict[str, Any]:
        """生成单条客户信息记录"""
        return {
            '客户ID': f'C{index + 1:06d}',
            '姓名': self.fake.name(),
            '身份证号码': self.generate_id_card(),
            '联系电话': self.generate_phone(),
            '银行卡号': self.generate_bank_account(),
            '开户行': random.choice(self.BANK_NAMES),
            '居住地址': self.generate_address(),
            '邮箱': self.fake.email(),
            '注册日期': self.fake.date_between(start_date='-5y', end_date='today').strftime('%Y-%m-%d'),
            '客户等级': random.choice(['普通', '黄金', '白金', '钻石']),
            '累计消费': round(random.uniform(1000.0, 500000.0), 2)
        }

    def generate_dataframe(
        self,
        record_type: str = 'financial',
        count: int = 100
    ) -> pd.DataFrame:
        """
        生成DataFrame
        
        Args:
            record_type: 记录类型 ('financial' 或 'customer')
            count: 记录数量
        
        Returns:
            pandas DataFrame
        """
        records = []
        
        for i in range(count):
            if record_type == 'financial':
                records.append(self.generate_financial_record(i))
            elif record_type == 'customer':
                records.append(self.generate_customer_record(i))
            else:
                records.append(self.generate_financial_record(i))
        
        return pd.DataFrame(records)

    def save_to_file(
        self,
        df: pd.DataFrame,
        output_path: str,
        sheet_name: str = 'Sheet1'
    ) -> None:
        """
        保存DataFrame到文件
        
        Args:
            df: pandas DataFrame
            output_path: 输出文件路径
            sheet_name: 工作表名称（仅对Excel有效）
        """
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        ext = output_path.suffix.lower()
        
        if ext == '.csv':
            df.to_csv(output_path, index=False, encoding='utf-8-sig')
        elif ext in ['.xlsx', '.xls']:
            df.to_excel(output_path, sheet_name=sheet_name, index=False, engine='openpyxl')
        else:
            raise ValueError(f"不支持的文件格式: {ext}")
        
        print(f"数据已保存到: {output_path}")

    def generate_multi_sheet_excel(
        self,
        output_path: str,
        counts: Dict[str, int] = None
    ) -> None:
        """
        生成多工作表Excel文件
        
        Args:
            output_path: 输出文件路径
            counts: 工作表名称和记录数量的字典
        """
        if counts is None:
            counts = {
                '交易记录': 200,
                '客户信息': 100,
                '账户明细': 150
            }
        
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        with pd.ExcelWriter(output_path, engine='openpyxl') as writer:
            for sheet_name, count in counts.items():
                if sheet_name == '交易记录':
                    df = self.generate_dataframe('financial', count)
                elif sheet_name == '客户信息':
                    df = self.generate_dataframe('customer', count)
                else:
                    df = self.generate_dataframe('financial', count)
                
                df.to_excel(writer, sheet_name=sheet_name, index=False)
                print(f"工作表 '{sheet_name}' 已生成 {count} 条记录")
        
        print(f"多工作表Excel已保存到: {output_path}")


def main():
    """生成demo数据文件"""
    generator = DemoDataGenerator()
    
    output_dir = Path('demo_data')
    output_dir.mkdir(exist_ok=True)
    
    print("=" * 50)
    print("开始生成Demo数据文件...")
    print("=" * 50)
    
    print("\n[1/5] 生成财务交易记录（CSV格式）...")
    df1 = generator.generate_dataframe('financial', 500)
    generator.save_to_file(df1, str(output_dir / 'financial_records.csv'))
    
    print("\n[2/5] 生成客户信息（Excel格式）...")
    df2 = generator.generate_dataframe('customer', 200)
    generator.save_to_file(df2, str(output_dir / 'customer_info.xlsx'))
    
    print("\n[3/5] 生成多工作表Excel文件...")
    generator.generate_multi_sheet_excel(
        str(output_dir / 'multi_sheet_data.xlsx'),
        counts={
            '交易流水': 300,
            '客户档案': 150,
            '账户余额': 100
        }
    )
    
    print("\n[4/5] 生成小规模测试数据（Excel）...")
    df4 = generator.generate_dataframe('financial', 50)
    generator.save_to_file(df4, str(output_dir / 'small_test_data.xlsx'))
    
    print("\n[5/5] 生成小规模测试数据（CSV）...")
    df5 = generator.generate_dataframe('customer', 30)
    generator.save_to_file(df5, str(output_dir / 'small_test_customer.csv'))
    
    print("\n" + "=" * 50)
    print("Demo数据生成完成！")
    print("生成的文件列表：")
    for f in output_dir.glob('*'):
        print(f"  - {f}")
    print("=" * 50)


if __name__ == '__main__':
    main()
