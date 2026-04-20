import pytest
import pandas as pd
import numpy as np
from pathlib import Path
import tempfile
import shutil
import json

from desensitizer import Desensitizer, FieldMapping
from file_handler import FileHandler
from mapper import MappingManager
from main import DataDesensitizer, parse_columns_arg, parse_custom_mapping_arg


class TestDesensitizerRules:
    """测试脱敏规则"""

    def setup_method(self):
        self.desensitizer = Desensitizer()

    def test_bank_account_various_lengths(self):
        """测试银行账号脱敏 - 各种长度"""
        cases = [
            ('6222021234567890', '************7890'),
            ('6222021234567890123', '***************0123'),
            ('1234', '1234'),
            ('123', '123'),
            ('', ''),
            (None, ''),
        ]
        for original, expected in cases:
            result = Desensitizer.desensitize_bank_account(original)
            assert result == expected, f"银行账号脱敏失败: {original} -> {result} (期望: {expected})"

    def test_phone_various_formats(self):
        """测试手机号/电话脱敏 - 各种格式"""
        cases = [
            ('13812345678', '138****5678'),
            ('15987654321', '159****4321'),
            ('+8613812345678', '+86****5678'),
            ('+12025551234', '+1****1234'),
            ('010-88888888', '010****8888'),
            ('021-55551234', '021****1234'),
            ('(010)88888888', '010****8888'),
            ('010 8888 8888', '010****8888'),
            ('88888888', '****8888'),
            ('1234', '1234'),
            ('', ''),
            (None, ''),
        ]
        for original, expected in cases:
            result = Desensitizer.desensitize_phone(original)
            assert result == expected, f"电话脱敏失败: {original} -> {result} (期望: {expected})"

    def test_id_card_18_and_15(self):
        """测试身份证号脱敏"""
        cases = [
            ('110101199001011234', '110101********1234'),
            ('110101900101123', '110101******123'),
            ('11010119900101123X', '110101********123X'),
            ('', ''),
            (None, ''),
        ]
        for original, expected in cases:
            result = Desensitizer.desensitize_id_card(original)
            assert result == expected, f"身份证脱敏失败: {original} -> {result} (期望: {expected})"

    def test_name_various_lengths(self):
        """测试姓名脱敏 - 各种长度"""
        cases = [
            ('张三', '张*'),
            ('李四', '李*'),
            ('张三丰', '张*丰'),
            ('欧阳峰', '欧阳*'),
            ('欧阳铁柱', '欧阳**柱'),
            ('司马长风', '司马**风'),
            ('诸葛孔明', '诸葛**明'),
            ('东方不败', '东方**败'),
            ('王', '王'),
            ('', ''),
            (None, ''),
        ]
        for original, expected in cases:
            result = Desensitizer.desensitize_name(original)
            assert result == expected, f"姓名脱敏失败: {original} -> {result} (期望: {expected})"

    def test_address_various_formats(self):
        """测试地址脱敏 - 各种格式"""
        cases = [
            ('北京市朝阳区建国路88号SOHO现代城A座1001室', '北京市朝阳区***'),
            ('上海市浦东新区张江高科技园区博云路2号', '上海市浦东新区***'),
            ('广东省深圳市南山区科技园路1号', '广东省深圳市南山区***'),
            ('北京市建国路88号', '北京市***'),
            ('朝阳区建国路88号', '朝阳区***'),
            ('海淀区中关村大街1号', '海淀区***'),
            ('江苏省苏州市工业园区星湖街188号', '江苏省苏州市工业园区***'),
            ('浙江省杭州市西湖区文三路90号', '浙江省杭州市西湖区***'),
            ('成都高新区天府大道1700号', '成都高新区***'),
            ('某某街道123号', '某某街道***'),
            ('', ''),
            (None, ''),
        ]
        for original, expected in cases:
            result = Desensitizer.desensitize_address(original)
            assert result == expected, f"地址脱敏失败: {original} -> {result} (期望: {expected})"

    def test_surname_detection(self):
        """测试复姓检测"""
        surnames_to_test = [
            ('欧阳铁柱', 2),
            ('司马长风', 2),
            ('诸葛孔明', 2),
            ('东方不败', 2),
            ('上官金虹', 2),
            ('张三', 1),
            ('李四', 1),
            ('王五', 1),
        ]
        for name, expected_len in surnames_to_test:
            result = Desensitizer._detect_surname_length(name)
            assert result == expected_len, f"姓氏检测失败: {name} -> {result} (期望: {expected_len})"

    def test_mapping_deduplication(self):
        """测试映射去重"""
        desensitizer = Desensitizer()
        
        phone1, mapping1 = desensitizer.desensitize_field('phone', '13812345678')
        phone2, mapping2 = desensitizer.desensitize_field('phone', '13812345678')
        
        assert mapping1.hash_key == mapping2.hash_key
        assert len(desensitizer.get_all_mappings()) == 1
        
        phone3, mapping3 = desensitizer.desensitize_field('phone', '13999999999')
        assert len(desensitizer.get_all_mappings()) == 2


class TestMappingManager:
    """测试映射管理器"""

    def setup_method(self):
        self.temp_dir = tempfile.mkdtemp()
        self.mapper = MappingManager()

    def teardown_method(self):
        shutil.rmtree(self.temp_dir)

    def test_add_and_get_mapping(self):
        """测试添加和获取映射"""
        mapping = FieldMapping(
            original='13812345678',
            desensitized='138****5678',
            field_type='phone'
        )
        
        self.mapper.add_mapping(mapping)
        
        original = self.mapper.get_original_value('138****5678', 'phone')
        assert original == '13812345678'

    def test_mapping_by_hash(self):
        """测试按哈希获取映射"""
        mapping = FieldMapping(
            original='张三',
            desensitized='张*',
            field_type='name'
        )
        
        self.mapper.add_mapping(mapping)
        
        retrieved = self.mapper.get_mapping_by_hash(mapping.hash_key)
        assert retrieved is not None
        assert retrieved.original == '张三'

    def test_mapping_by_original(self):
        """测试按原始值获取映射"""
        mapping = FieldMapping(
            original='110101199001011234',
            desensitized='110101********1234',
            field_type='id_card'
        )
        
        self.mapper.add_mapping(mapping)
        
        retrieved = self.mapper.get_mapping_by_original('110101199001011234', 'id_card')
        assert retrieved is not None
        assert retrieved.desensitized == '110101********1234'

    def test_save_and_load(self):
        """测试保存和加载映射文件"""
        mapping1 = FieldMapping(
            original='13812345678',
            desensitized='138****5678',
            field_type='phone'
        )
        mapping2 = FieldMapping(
            original='张三',
            desensitized='张*',
            field_type='name'
        )
        
        self.mapper.add_mapping(mapping1)
        self.mapper.add_mapping(mapping2)
        self.mapper.register_file(
            'test.xlsx',
            '/path/to/test.xlsx',
            ['电话', '姓名'],
            {'电话': 'phone', '姓名': 'name'}
        )
        
        mapping_file = Path(self.temp_dir) / 'mapping.json'
        self.mapper.save_to_file(str(mapping_file))
        
        loaded = MappingManager.load_from_file(str(mapping_file))
        
        assert len(loaded.get_all_mappings()) == 2
        assert 'test.xlsx' in loaded.get_file_names()
        assert loaded.get_sensitive_columns('test.xlsx') == {'电话': 'phone', '姓名': 'name'}

    def test_restore_series(self):
        """测试还原Series"""
        mapping = FieldMapping(
            original='13812345678',
            desensitized='138****5678',
            field_type='phone'
        )
        self.mapper.add_mapping(mapping)
        
        series = pd.Series(['138****5678', '139****9999'])
        restored = self.mapper.restore_series(series, 'phone', warn_on_missing=False)
        
        assert restored.iloc[0] == '13812345678'
        assert restored.iloc[1] == '139****9999'

    def test_merge_mappings(self):
        """测试合并映射"""
        mapper1 = MappingManager()
        mapper1.add_mapping(FieldMapping('13812345678', '138****5678', 'phone'))
        
        mapper2 = MappingManager()
        mapper2.add_mapping(FieldMapping('13999999999', '139****9999', 'phone'))
        
        mapper1.merge(mapper2)
        
        assert mapper1.get_stats()['total_mappings'] == 2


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

    def test_multi_sheet_independent_detection(self):
        """测试多工作表独立检测列"""
        desensitizer = DataDesensitizer(num_workers=1)
        
        df1 = pd.DataFrame({
            '客户名称': ['张三', '李四'],
            '手机号': ['13812345678', '13999999999'],
            '金额': ['1000', '2000']
        }, dtype=str)
        
        df2 = pd.DataFrame({
            '姓名': ['王五', '赵六'],
            '联系电话': ['15888888888', '15977777777'],
            '备注': ['测试1', '测试2']
        }, dtype=str)
        
        test_file = self.input_dir / 'multi_sheet.xlsx'
        with pd.ExcelWriter(str(test_file), engine='openpyxl') as writer:
            df1.to_excel(writer, sheet_name='Sheet1', index=False)
            df2.to_excel(writer, sheet_name='Sheet2', index=False)
        
        mapper = MappingManager()
        result = desensitizer.process_single_file(
            str(test_file),
            str(self.output_dir / 'desensitized.xlsx'),
            mapper
        )
        
        assert result['success'] == True
        
        data_dict, sheets = FileHandler.read_file(str(self.output_dir / 'desensitized.xlsx'))
        
        sheet1_df = data_dict['Sheet1']
        sheet2_df = data_dict['Sheet2']
        
        for idx, row in df1.iterrows():
            assert sheet1_df.at[idx, '客户名称'] != row['客户名称']
            assert sheet1_df.at[idx, '手机号'] != row['手机号']
        
        for idx, row in df2.iterrows():
            assert sheet2_df.at[idx, '姓名'] != row['姓名']
            assert sheet2_df.at[idx, '联系电话'] != row['联系电话']

    def test_value_based_restore(self):
        """测试基于值的还原（不依赖行号）"""
        desensitizer = DataDesensitizer(num_workers=1)
        
        df = pd.DataFrame({
            '客户名称': ['张三', '李四', '张三', '王五'],
            '手机号': ['13812345678', '13999999999', '13812345678', '15888888888']
        }, dtype=str)
        
        test_file = self.input_dir / 'test.xlsx'
        FileHandler.write_file(str(test_file), {'Sheet1': df})
        
        mapper = MappingManager()
        desensitizer.process_single_file(
            str(test_file),
            str(self.output_dir / 'desensitized.xlsx'),
            mapper
        )
        
        mapping_file = self.output_dir / 'mapping.json'
        mapper.save_to_file(str(mapping_file))
        
        desensitized_file = self.output_dir / 'desensitized.xlsx'
        desensitized_data, _ = FileHandler.read_file(str(desensitized_file))
        desensitized_df = desensitized_data['Sheet1']
        
        shuffled_df = desensitized_df.sample(frac=1).reset_index(drop=True)
        
        shuffled_file = self.output_dir / 'shuffled.xlsx'
        FileHandler.write_file(str(shuffled_file), {'Sheet1': shuffled_df})
        
        restored_file = self.output_dir / 'restored.xlsx'
        result = DataDesensitizer.restore_data(
            str(shuffled_file),
            str(mapping_file),
            str(restored_file)
        )
        
        assert result['success'] == True
        
        restored_data, _ = FileHandler.read_file(str(restored_file))
        restored_df = restored_data['Sheet1']
        
        original_values = set(df['客户名称'].tolist() + df['手机号'].tolist())
        restored_values = set(restored_df['客户名称'].tolist() + restored_df['手机号'].tolist())
        
        assert original_values == restored_values

    def test_custom_columns_arg(self):
        """测试自定义列参数"""
        desensitizer = DataDesensitizer(num_workers=1)
        
        df = pd.DataFrame({
            '用户姓名': ['张三', '李四'],
            '联系方式': ['13812345678', '13999999999'],
            '其他字段': ['A', 'B']
        }, dtype=str)
        
        test_file = self.input_dir / 'test.xlsx'
        FileHandler.write_file(str(test_file), {'Sheet1': df})
        
        mapper = MappingManager()
        result = desensitizer.process_single_file(
            str(test_file),
            str(self.output_dir / 'desensitized.xlsx'),
            mapper,
            columns_to_desensitize={'用户姓名': 'name', '联系方式': 'phone'}
        )
        
        assert result['success'] == True
        
        data_dict, _ = FileHandler.read_file(str(self.output_dir / 'desensitized.xlsx'))
        result_df = data_dict['Sheet1']
        
        for idx, row in df.iterrows():
            assert result_df.at[idx, '用户姓名'] != row['用户姓名']
            assert result_df.at[idx, '联系方式'] != row['联系方式']
            assert result_df.at[idx, '其他字段'] == row['其他字段']

    def test_custom_mapping(self):
        """测试自定义列名映射"""
        desensitizer = DataDesensitizer(num_workers=1)
        
        df = pd.DataFrame({
            '用户姓名': ['张三', '李四'],
            '联系电话': ['13812345678', '13999999999']
        }, dtype=str)
        
        test_file = self.input_dir / 'test.xlsx'
        FileHandler.write_file(str(test_file), {'Sheet1': df})
        
        mapper = MappingManager()
        result = desensitizer.process_single_file(
            str(test_file),
            str(self.output_dir / 'desensitized.xlsx'),
            mapper,
            custom_mapping={'用户姓名': 'name', '联系电话': 'phone'}
        )
        
        assert result['success'] == True
        
        data_dict, _ = FileHandler.read_file(str(self.output_dir / 'desensitized.xlsx'))
        result_df = data_dict['Sheet1']
        
        for idx, row in df.iterrows():
            assert result_df.at[idx, '用户姓名'] != row['用户姓名']
            assert result_df.at[idx, '联系电话'] != row['联系电话']

    def test_parse_columns_arg(self):
        """测试解析列参数"""
        result = parse_columns_arg('客户姓名:name,联系电话:phone,身份证号:id_card')
        
        assert result == {
            '客户姓名': 'name',
            '联系电话': 'phone',
            '身份证号': 'id_card'
        }

    def test_mapping_deduplication_integration(self):
        """测试集成中的映射去重"""
        desensitizer = DataDesensitizer(num_workers=1)
        
        repeated_name = '张三'
        repeated_phone = '13812345678'
        
        df = pd.DataFrame({
            '客户名称': [repeated_name, repeated_name, repeated_name, '李四'],
            '手机号': [repeated_phone, repeated_phone, '13999999999', '15888888888']
        }, dtype=str)
        
        test_file = self.input_dir / 'test.xlsx'
        FileHandler.write_file(str(test_file), {'Sheet1': df})
        
        mapper = MappingManager()
        desensitizer.process_single_file(
            str(test_file),
            str(self.output_dir / 'desensitized.xlsx'),
            mapper
        )
        
        stats = mapper.get_stats()
        
        assert stats['total_mappings'] == 5

    def test_large_data_performance(self):
        """测试大数据量性能（向量化操作）"""
        desensitizer = DataDesensitizer(num_workers=1)
        
        import random
        names = ['张三', '李四', '王五', '赵六', '钱七', '孙八', '周九', '吴十']
        phones = [f'138{random.randint(10000000, 99999999)}' for _ in range(100)]
        
        large_data = {
            '客户名称': [random.choice(names) for _ in range(1000)],
            '手机号': [random.choice(phones) for _ in range(1000)]
        }
        df = pd.DataFrame(large_data, dtype=str)
        
        test_file = self.input_dir / 'large_test.xlsx'
        FileHandler.write_file(str(test_file), {'Sheet1': df})
        
        mapper = MappingManager()
        result = desensitizer.process_single_file(
            str(test_file),
            str(self.output_dir / 'desensitized.xlsx'),
            mapper
        )
        
        assert result['success'] == True
        assert result['elapsed_seconds'] < 30


class TestBoundaryCases:
    """边界情况测试"""

    def setup_method(self):
        self.temp_dir = tempfile.mkdtemp()

    def teardown_method(self):
        shutil.rmtree(self.temp_dir)

    def test_empty_values(self):
        """测试空值处理"""
        cases = [
            (None, ''),
            ('', ''),
            ('   ', ''),
        ]
        
        for value, expected in cases:
            assert Desensitizer.desensitize_name(value) == expected
            assert Desensitizer.desensitize_phone(value) == expected
            assert Desensitizer.desensitize_bank_account(value) == expected
            assert Desensitizer.desensitize_id_card(value) == expected
            assert Desensitizer.desensitize_address(value) == expected

    def test_numeric_values(self):
        """测试数值类型输入"""
        phone_int = 13812345678
        result = Desensitizer.desensitize_phone(phone_int)
        assert result == '138****5678'
        
        bank_account = 6222021234567890
        result = Desensitizer.desensitize_bank_account(bank_account)
        assert result == '************7890'

    def test_compound_surname_edge_cases(self):
        """测试复姓边界情况"""
        cases = [
            ('欧阳', '欧阳*'),
            ('司马', '司马*'),
            ('诸葛', '诸葛*'),
            ('欧阳一', '欧阳*'),
            ('司马二', '司马*'),
        ]
        
        for name, expected in cases:
            result = Desensitizer.desensitize_name(name)
            assert result == expected, f"复姓边界失败: {name} -> {result} (期望: {expected})"

    def test_address_without_province(self):
        """测试没有省份的地址"""
        cases = [
            ('杭州市西湖区文三路', '杭州市西湖区***'),
            ('深圳市南山区科技园', '深圳市南山区***'),
            ('朝阳区建国路88号', '朝阳区***'),
            ('海淀区中关村', '海淀区***'),
        ]
        
        for address, expected in cases:
            result = Desensitizer.desensitize_address(address)
            assert result == expected, f"地址边界失败: {address} -> {result} (期望: {expected})"

    def test_phone_with_various_separators(self):
        """测试带各种分隔符的电话号"""
        cases = [
            ('138-1234-5678', '138****5678'),
            ('138 1234 5678', '138****5678'),
            ('(138)12345678', '138****5678'),
            ('138.1234.5678', '138****5678'),
        ]
        
        for phone, expected in cases:
            result = Desensitizer.desensitize_phone(phone)
            assert result == expected, f"电话分隔符处理失败: {phone} -> {result} (期望: {expected})"


class TestConflictHandling:
    """冲突处理测试"""

    def test_name_conflict_detection(self):
        """测试姓名冲突检测"""
        mapper = MappingManager()
        
        mapper.add_mapping(FieldMapping('张三', '张*', 'name'))
        mapper.add_mapping(FieldMapping('张四', '张*', 'name'))
        
        assert mapper.has_conflicts() == True
        assert len(mapper.get_conflicts()) == 1
        
        all_originals = mapper.get_all_original_values('张*', 'name')
        assert '张三' in all_originals
        assert '张四' in all_originals

    def test_name_conflict_restore(self):
        """测试姓名冲突还原"""
        mapper = MappingManager()
        
        mapper.add_mapping(FieldMapping('张三', '张*', 'name'))
        mapper.add_mapping(FieldMapping('张四', '张*', 'name'))
        
        original = mapper.get_original_value('张*', 'name')
        assert original in ['张三', '张四']
        
        all_originals = mapper.get_all_original_values('张*', 'name')
        assert len(all_originals) == 2

    def test_no_conflict(self):
        """测试无冲突情况"""
        mapper = MappingManager()
        
        mapper.add_mapping(FieldMapping('张三', '张*', 'name'))
        mapper.add_mapping(FieldMapping('李四', '李*', 'name'))
        
        assert mapper.has_conflicts() == False
        assert len(mapper.get_conflicts()) == 0

    def test_same_value_different_field_type(self):
        """测试相同值不同字段类型不冲突"""
        mapper = MappingManager()
        
        mapper.add_mapping(FieldMapping('张三', '张*', 'name'))
        mapper.add_mapping(FieldMapping('张三', '张*', 'address'))
        
        assert mapper.has_conflicts() == False
        
        original_name = mapper.get_original_value('张*', 'name')
        original_address = mapper.get_original_value('张*', 'address')
        assert original_name == '张三'
        assert original_address == '张三'


def run_all_tests():
    """运行所有测试"""
    pytest.main([__file__, '-v', '--tb=short'])


if __name__ == '__main__':
    run_all_tests()
