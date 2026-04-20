import pytest
import pandas as pd
from pathlib import Path
import tempfile
import shutil
from unittest.mock import patch

from desensitizer import Desensitizer
from file_handler import FileHandler
from mapper import MappingManager
from main import DataDesensitizer
from generate_demo_data import DemoDataGenerator


class TestDesensitizer:
    """测试脱敏规则类"""

    def test_desensitize_bank_account(self):
        """测试银行账号脱敏：仅保留后4位"""
        cases = [
            ('6222021234567890', '************7890'),
            ('1234567890123456789', '***************6789'),
            ('1234', '1234'),
            ('123', '123'),
            ('', ''),
            (None, ''),
        ]
        for original, expected in cases:
            result = Desensitizer.desensitize_bank_account(original)
            assert result == expected, f"银行账号脱敏失败: {original} -> {result} (期望: {expected})"

    def test_desensitize_phone(self):
        """测试手机号脱敏：中间4位掩码"""
        cases = [
            ('13812345678', '138****5678'),
            ('15987654321', '159****4321'),
            ('12345', '12345'),
            ('', ''),
        ]
        for original, expected in cases:
            result = Desensitizer.desensitize_phone(original)
            assert result == expected, f"手机号脱敏失败: {original} -> {result} (期望: {expected})"

    def test_desensitize_id_card_18(self):
        """测试18位身份证号脱敏：出生日期掩码"""
        original = '110101199001011234'
        result = Desensitizer.desensitize_id_card(original)
        expected = '110101********1234'
        assert result == expected, f"身份证脱敏失败: {original} -> {result} (期望: {expected})"
        assert result[:6] == original[:6], "前6位地区码应该保留"
        assert result[-4:] == original[-4:], "后4位应该保留"
        assert '*' in result, "应该包含掩码字符"

    def test_desensitize_id_card_15(self):
        """测试15位身份证号脱敏"""
        original = '110101900101123'
        result = Desensitizer.desensitize_id_card(original)
        expected = '110101******123'
        assert result == expected, f"15位身份证脱敏失败: {original} -> {result} (期望: {expected})"

    def test_desensitize_name(self):
        """测试客户名称脱敏：仅保留首尾字符"""
        cases = [
            ('张三丰', '张*丰'),
            ('李四', '李*'),
            ('欧阳铁柱', '欧**柱'),
            ('司马长风', '司**风'),
            ('王', '王'),
            ('', ''),
        ]
        for original, expected in cases:
            result = Desensitizer.desensitize_name(original)
            assert result == expected, f"姓名脱敏失败: {original} -> {result} (期望: {expected})"

    def test_desensitize_address(self):
        """测试地址脱敏"""
        cases = [
            ('北京市朝阳区建国路88号', '北京市朝阳区***'),
            ('上海市浦东新区张江高科技园区', '上海市浦东新区***'),
            ('广东省深圳市南山区科技园路', '广东省深圳市南山区***'),
        ]
        for original, expected in cases:
            result = Desensitizer.desensitize_address(original)
            assert result.endswith('***'), f"地址脱敏应该以***结尾: {original} -> {result}"

    def test_desensitize_field(self):
        """测试按字段类型脱敏"""
        cases = [
            ('bank_account', '6222021234567890', '************7890'),
            ('phone', '13812345678', '138****5678'),
            ('id_card', '110101199001011234', '110101********1234'),
            ('name', '张三丰', '张*丰'),
            ('address', '北京市朝阳区建国路88号', '北京市朝阳区***'),
        ]
        for field_type, original, expected_desensitized in cases:
            desensitized, mapping = Desensitizer.desensitize_field(field_type, original)
            assert desensitized == expected_desensitized, f"{field_type}脱敏失败"
            assert mapping is not None, "应该返回映射信息"
            assert mapping['original'] == original, "映射应该包含原始值"
            assert mapping['desensitized'] == expected_desensitized, "映射应该包含脱敏后的值"
            assert mapping['type'] == field_type, "映射应该包含字段类型"

    def test_restore_field(self):
        """测试还原字段"""
        mapping = {
            'original': '13812345678',
            'desensitized': '138****5678',
            'type': 'phone'
        }
        restored = Desensitizer.restore_field(mapping)
        assert restored == '13812345678', "还原失败"


class TestFileHandler:
    """测试文件处理类"""

    def setup_method(self):
        self.temp_dir = tempfile.mkdtemp()
        self.test_data = pd.DataFrame({
            '客户名称': ['张三', '李四', '王五'],
            '手机号': ['13812345678', '15987654321', '13611112222'],
            '金额': ['1000.0', '2000.0', '3000.0']
        }, dtype=str)

    def teardown_method(self):
        shutil.rmtree(self.temp_dir)

    def test_is_supported_format(self):
        """测试支持的格式"""
        assert FileHandler.is_supported_format('test.xlsx') == True
        assert FileHandler.is_supported_format('test.xls') == True
        assert FileHandler.is_supported_format('test.csv') == True
        assert FileHandler.is_supported_format('test.txt') == False
        assert FileHandler.is_supported_format('test.pdf') == False

    def test_write_read_csv(self):
        """测试CSV文件读写"""
        csv_path = Path(self.temp_dir) / 'test.csv'
        
        FileHandler.write_file(str(csv_path), {'Sheet1': self.test_data})
        
        data_dict, sheets = FileHandler.read_file(str(csv_path))
        
        assert sheets == ['Sheet1']
        assert len(data_dict) == 1
        pd.testing.assert_frame_equal(data_dict['Sheet1'], self.test_data)

    def test_write_read_excel(self):
        """测试Excel文件读写"""
        excel_path = Path(self.temp_dir) / 'test.xlsx'
        
        FileHandler.write_file(str(excel_path), {'Sheet1': self.test_data})
        
        data_dict, sheets = FileHandler.read_file(str(excel_path))
        
        assert sheets == ['Sheet1']
        assert len(data_dict) == 1
        pd.testing.assert_frame_equal(data_dict['Sheet1'], self.test_data)

    def test_validate_structure(self):
        """测试结构验证"""
        df1 = pd.DataFrame({'A': [1, 2], 'B': [3, 4]})
        df2 = pd.DataFrame({'A': [5, 6], 'B': [7, 8]})
        df3 = pd.DataFrame({'A': [1, 2, 3], 'B': [4, 5, 6]})
        df4 = pd.DataFrame({'C': [1, 2], 'D': [3, 4]})
        
        assert FileHandler.validate_structure({'Sheet1': df1}, {'Sheet1': df2}) == True
        assert FileHandler.validate_structure({'Sheet1': df1}, {'Sheet1': df3}) == False
        assert FileHandler.validate_structure({'Sheet1': df1}, {'Sheet1': df4}) == False
        assert FileHandler.validate_structure({'Sheet1': df1}, {'Sheet2': df1}) == False
        assert FileHandler.validate_structure({'Sheet1': df1, 'Sheet2': df2}, {'Sheet1': df1}) == False


class TestMappingManager:
    """测试映射管理类"""

    def setup_method(self):
        self.temp_dir = tempfile.mkdtemp()

    def teardown_method(self):
        shutil.rmtree(self.temp_dir)

    def test_add_and_get_field_mapping(self):
        """测试添加和获取字段映射"""
        manager = MappingManager()
        
        manager.add_file_mapping(
            file_name='test.xlsx',
            file_path='/path/to/test.xlsx',
            columns=['客户名称', '手机号'],
            sensitive_columns={'客户名称': 'name', '手机号': 'phone'}
        )
        
        manager.add_field_mapping(
            file_name='test.xlsx',
            sheet_name='Sheet1',
            row_index=0,
            column_name='客户名称',
            original_value='张三',
            desensitized_value='张*',
            field_type='name'
        )
        
        manager.add_field_mapping(
            file_name='test.xlsx',
            sheet_name='Sheet1',
            row_index=0,
            column_name='手机号',
            original_value='13812345678',
            desensitized_value='138****5678',
            field_type='phone'
        )
        
        original_name = manager.get_original_value('test.xlsx', 'Sheet1', 0, '客户名称')
        original_phone = manager.get_original_value('test.xlsx', 'Sheet1', 0, '手机号')
        
        assert original_name == '张三'
        assert original_phone == '13812345678'

    def test_save_and_load_mapping(self):
        """测试保存和加载映射文件"""
        manager = MappingManager()
        
        manager.add_file_mapping(
            file_name='test.xlsx',
            file_path='/path/to/test.xlsx',
            columns=['客户名称'],
            sensitive_columns={'客户名称': 'name'}
        )
        
        manager.add_field_mapping(
            file_name='test.xlsx',
            sheet_name='Sheet1',
            row_index=0,
            column_name='客户名称',
            original_value='张三',
            desensitized_value='张*',
            field_type='name'
        )
        
        mapping_path = Path(self.temp_dir) / 'mapping.json'
        manager.save_to_file(str(mapping_path))
        
        loaded_manager = MappingManager.load_from_file(str(mapping_path))
        
        assert loaded_manager.get_original_value('test.xlsx', 'Sheet1', 0, '客户名称') == '张三'
        assert loaded_manager.get_sensitive_columns('test.xlsx') == {'客户名称': 'name'}

    def test_get_file_names_and_sheet_names(self):
        """测试获取文件名和工作表名"""
        manager = MappingManager()
        
        manager.add_file_mapping(
            file_name='file1.xlsx',
            file_path='/path/to/file1.xlsx',
            columns=['A'],
            sensitive_columns={}
        )
        
        manager.add_file_mapping(
            file_name='file2.csv',
            file_path='/path/to/file2.csv',
            columns=['B'],
            sensitive_columns={}
        )
        
        manager.add_field_mapping('file1.xlsx', 'Sheet1', 0, 'A', '1', '*', 'test')
        manager.add_field_mapping('file1.xlsx', 'Sheet2', 0, 'A', '2', '*', 'test')
        
        file_names = manager.get_file_names()
        assert 'file1.xlsx' in file_names
        assert 'file2.csv' in file_names
        
        sheet_names = manager.get_sheet_names('file1.xlsx')
        assert 'Sheet1' in sheet_names
        assert 'Sheet2' in sheet_names


class TestDataDesensitizerIntegration:
    """集成测试"""

    def setup_method(self):
        self.temp_dir = tempfile.mkdtemp()
        self.input_dir = Path(self.temp_dir) / 'input'
        self.output_dir = Path(self.temp_dir) / 'output'
        self.input_dir.mkdir()
        self.output_dir.mkdir()

    def teardown_method(self):
        shutil.rmtree(self.temp_dir)

    def test_full_desensitize_flow(self):
        """测试完整的脱敏流程"""
        generator = DemoDataGenerator()
        
        df = generator.generate_dataframe('financial', 10)
        
        test_file = self.input_dir / 'test.xlsx'
        FileHandler.write_file(str(test_file), {'Sheet1': df})
        
        desensitizer = DataDesensitizer()
        
        mapping_file = self.output_dir / 'mapping.json'
        results = desensitizer.process_files(
            input_files=[str(test_file)],
            output_dir=str(self.output_dir),
            mapping_file=str(mapping_file)
        )
        
        assert len(results) == 1
        assert results[0]['success'] == True
        assert results[0]['structure_valid'] == True
        
        desensitized_file = self.output_dir / 'desensitized_test.xlsx'
        assert desensitized_file.exists()
        
        original_data, _ = FileHandler.read_file(str(test_file))
        desensitized_data, _ = FileHandler.read_file(str(desensitized_file))
        
        original_df = original_data['Sheet1']
        desensitized_df = desensitized_data['Sheet1']
        
        for col in ['客户名称', '姓名', '身份证号', '身份证号码', '手机号', '联系电话', '银行账号', '银行卡号', '详细地址', '居住地址']:
            if col in original_df.columns:
                for idx, row in original_df.iterrows():
                    original_value = str(row[col])
                    desensitized_value = str(desensitized_df.at[idx, col])
                    
                    assert original_value != desensitized_value or original_value == '', f"字段 {col} 第 {idx} 行未脱敏: {original_value}"

    def test_restore_flow(self):
        """测试还原流程"""
        generator = DemoDataGenerator()
        df = generator.generate_dataframe('financial', 5)
        
        test_file = self.input_dir / 'test.xlsx'
        FileHandler.write_file(str(test_file), {'Sheet1': df})
        
        desensitizer = DataDesensitizer()
        mapping_file = self.output_dir / 'mapping.json'
        desensitizer.process_files(
            input_files=[str(test_file)],
            output_dir=str(self.output_dir),
            mapping_file=str(mapping_file)
        )
        
        desensitized_file = self.output_dir / 'desensitized_test.xlsx'
        restored_file = self.output_dir / 'restored_test.xlsx'
        
        success = DataDesensitizer.restore_data(
            desensitized_file=str(desensitized_file),
            mapping_file=str(mapping_file),
            output_file=str(restored_file)
        )
        
        assert success == True, "还原失败"
        
        original_data, _ = FileHandler.read_file(str(test_file))
        restored_data, _ = FileHandler.read_file(str(restored_file))
        
        original_df = original_data['Sheet1']
        restored_df = restored_data['Sheet1']
        
        sensitive_cols = ['客户名称', '姓名', '身份证号', '身份证号码', '手机号', '联系电话', '银行账号', '银行卡号', '详细地址', '居住地址']
        
        for col in sensitive_cols:
            if col in original_df.columns:
                for idx, row in original_df.iterrows():
                    original_value = str(row[col])
                    restored_value = str(restored_df.at[idx, col])
                    
                    assert original_value == restored_value, f"字段 {col} 第 {idx} 行还原失败: 期望 {original_value}, 实际 {restored_value}"

    def test_batch_processing(self):
        """测试批量处理"""
        generator = DemoDataGenerator()
        
        df1 = generator.generate_dataframe('financial', 5)
        df2 = generator.generate_dataframe('customer', 5)
        
        file1 = self.input_dir / 'file1.xlsx'
        file2 = self.input_dir / 'file2.csv'
        
        FileHandler.write_file(str(file1), {'Sheet1': df1})
        FileHandler.write_file(str(file2), {'Sheet1': df2})
        
        desensitizer = DataDesensitizer()
        mapping_file = self.output_dir / 'mapping.json'
        
        results = desensitizer.process_files(
            input_files=[str(file1), str(file2)],
            output_dir=str(self.output_dir),
            mapping_file=str(mapping_file)
        )
        
        assert len(results) == 2
        assert all(r['success'] for r in results)
        
        desensitized_files = list(self.output_dir.glob('desensitized_*'))
        assert len(desensitized_files) == 2

    def test_structure_preservation(self):
        """测试文件结构保持"""
        generator = DemoDataGenerator()
        
        multi_sheet_file = self.input_dir / 'multi_sheet.xlsx'
        
        with pd.ExcelWriter(str(multi_sheet_file), engine='openpyxl') as writer:
            generator.generate_dataframe('financial', 10).to_excel(writer, sheet_name='交易记录', index=False)
            generator.generate_dataframe('customer', 5).to_excel(writer, sheet_name='客户信息', index=False)
        
        desensitizer = DataDesensitizer()
        mapping_file = self.output_dir / 'mapping.json'
        
        desensitizer.process_files(
            input_files=[str(multi_sheet_file)],
            output_dir=str(self.output_dir),
            mapping_file=str(mapping_file)
        )
        
        desensitized_file = self.output_dir / 'desensitized_multi_sheet.xlsx'
        
        original_data, original_sheets = FileHandler.read_file(str(multi_sheet_file))
        desensitized_data, desensitized_sheets = FileHandler.read_file(str(desensitized_file))
        
        assert original_sheets == desensitized_sheets, "工作表数量或名称不一致"
        
        for sheet in original_sheets:
            original_df = original_data[sheet]
            desensitized_df = desensitized_data[sheet]
            
            assert list(original_df.columns) == list(desensitized_df.columns), f"工作表 {sheet} 列名不一致"
            assert len(original_df) == len(desensitized_df), f"工作表 {sheet} 行数不一致"


class TestDemoDataGenerator:
    """测试Demo数据生成器"""

    def test_generate_bank_account(self):
        """测试生成银行账号"""
        generator = DemoDataGenerator()
        
        for _ in range(10):
            account = generator.generate_bank_account()
            assert account.isdigit(), f"银行账号应该是纯数字: {account}"
            assert 16 <= len(account) <= 19, f"银行账号长度应该在16-19位: {account}"

    def test_generate_id_card(self):
        """测试生成身份证号"""
        generator = DemoDataGenerator()
        
        for _ in range(10):
            id_card = generator.generate_id_card()
            assert len(id_card) == 18, f"身份证号应该是18位: {id_card}"
            assert id_card[:17].isdigit(), f"前17位应该是数字: {id_card}"
            assert id_card[17] in '0123456789X', f"校验位不正确: {id_card}"

    def test_generate_phone(self):
        """测试生成手机号"""
        generator = DemoDataGenerator()
        
        for _ in range(10):
            phone = generator.generate_phone()
            assert len(phone) == 11, f"手机号应该是11位: {phone}"
            assert phone.isdigit(), f"手机号应该是纯数字: {phone}"
            assert phone[0] == '1', f"手机号应该以1开头: {phone}"

    def test_generate_dataframe(self):
        """测试生成DataFrame"""
        generator = DemoDataGenerator()
        
        df = generator.generate_dataframe('financial', 100)
        assert len(df) == 100, "生成的行数不正确"
        
        required_cols = ['客户名称', '身份证号', '手机号', '银行账号', '详细地址']
        for col in required_cols:
            assert col in df.columns, f"缺少必要列: {col}"
        
        df_customer = generator.generate_dataframe('customer', 50)
        assert len(df_customer) == 50, "生成的客户信息行数不正确"
        
        customer_cols = ['姓名', '身份证号码', '联系电话', '银行卡号', '居住地址']
        for col in customer_cols:
            assert col in df_customer.columns, f"缺少客户信息列: {col}"


def run_all_tests():
    """运行所有测试"""
    pytest.main([__file__, '-v', '--tb=short'])


if __name__ == '__main__':
    run_all_tests()
