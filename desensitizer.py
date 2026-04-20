import re
import hashlib
from typing import Dict, Tuple, Optional, List, Any, Set
from dataclasses import dataclass, field
from collections import defaultdict


@dataclass
class FieldMapping:
    """字段映射：按值存储，不按行号"""
    original: str
    desensitized: str
    field_type: str
    hash_key: str = ''
    
    def __post_init__(self):
        if not self.hash_key:
            self.hash_key = self._generate_hash()
    
    def _generate_hash(self) -> str:
        """生成唯一哈希键用于去重"""
        combined = f"{self.original}|{self.field_type}"
        return hashlib.md5(combined.encode('utf-8')).hexdigest()[:16]


class Desensitizer:
    """数据脱敏工具类 - 优化版"""

    CHINESE_SURNAMES = {
        '欧阳', '太史', '端木', '上官', '司马', '东方', '独孤', '南宫',
        '万俟', '闻人', '夏侯', '诸葛', '尉迟', '公羊', '赫连', '澹台',
        '皇甫', '宗政', '濮阳', '公冶', '太叔', '申屠', '公孙', '仲孙',
        '轩辕', '令狐', '钟离', '宇文', '长孙', '慕容', '鲜于', '闾丘',
        '司徒', '司空', '亓官', '司寇', '仉', '督', '子车', '颛孙',
        '端木', '巫马', '公西', '漆雕', '乐正', '壤驷', '公良', '拓跋',
        '夹谷', '宰父', '谷梁', '晋', '楚', '闫', '法', '汝', '鄢',
        '涂', '钦', '段干', '百里', '东郭', '南门', '呼延', '归', '海',
        '羊舌', '微生', '岳', '帅', '缑', '亢', '况', '后', '有', '琴',
        '梁丘', '左丘', '东门', '西门', '商', '牟', '佘', '佴', '伯',
        '赏', '南宫', '墨', '哈', '谯', '笪', '年', '爱', '阳', '佟',
        '第五', '言', '福'
    }

    PROVINCES = {
        '北京市', '天津市', '河北省', '山西省', '内蒙古自治区',
        '辽宁省', '吉林省', '黑龙江省', '上海市', '江苏省',
        '浙江省', '安徽省', '福建省', '江西省', '山东省',
        '河南省', '湖北省', '湖南省', '广东省', '广西壮族自治区',
        '海南省', '重庆市', '四川省', '贵州省', '云南省',
        '西藏自治区', '陕西省', '甘肃省', '青海省', '宁夏回族自治区',
        '新疆维吾尔自治区', '台湾省', '香港特别行政区', '澳门特别行政区'
    }

    def __init__(self):
        self._value_mappings: Dict[str, FieldMapping] = {}
        self._stats = defaultdict(int)

    @staticmethod
    def _is_null_or_empty(value: Any) -> bool:
        """检查值是否为空"""
        if value is None:
            return True
        if isinstance(value, str):
            return value.strip() == ''
        if pd.isna(value) if 'pd' in dir() else False:
            return True
        return False

    @classmethod
    def desensitize_bank_account(cls, account: Any) -> str:
        """
        银行账号脱敏：仅保留后4位
        规则：
        - 16位账号：前12位掩码，后4位保留
        - 19位账号：前15位掩码，后4位保留
        - 小于等于4位：原样返回
        - 空值：返回空字符串
        """
        if cls._is_null_or_empty(account):
            return ''
        
        account_str = str(account).strip()
        
        if not account_str.isdigit():
            return account_str
        
        if len(account_str) <= 4:
            return account_str
        
        return '*' * (len(account_str) - 4) + account_str[-4:]

    @classmethod
    def desensitize_phone(cls, phone: Any) -> str:
        """
        手机号/电话脱敏：智能识别多种格式
        规则：
        - 11位中国大陆手机号：中间4位掩码 (138****5678)
        - 带+号的国际号码：保留国家码，中间掩码
        - 带区号的座机号：中间4位掩码
        - 带分隔符的号码：先移除分隔符再处理
        """
        if cls._is_null_or_empty(phone):
            return ''
        
        phone_str = str(phone).strip()
        
        cleaned_phone = re.sub(r'[\s\-\(\)\.]', '', phone_str)
        
        if not cleaned_phone:
            return phone_str
        
        if cleaned_phone.startswith('+'):
            if len(cleaned_phone) > 4:
                country_code_2 = cleaned_phone[1:3]
                remaining_2 = cleaned_phone[3:]
                
                if len(remaining_2) == 11 and remaining_2[0] == '1':
                    return f'+{country_code_2}****' + remaining_2[-4:]
            
            if len(cleaned_phone) > 2:
                country_code_1 = cleaned_phone[1:2]
                remaining_1 = cleaned_phone[2:]
                
                if len(remaining_1) >= 8:
                    return f'+{country_code_1}****' + remaining_1[-4:]
            
            country_code_match = re.match(r'^\+(\d{1,3})', cleaned_phone)
            if country_code_match:
                country_code = country_code_match.group(1)
                remaining = cleaned_phone[len(country_code) + 1:]
                
                if len(remaining) >= 8:
                    return f'+{country_code}****' + remaining[-4:]
                elif len(remaining) >= 4:
                    return f'+{country_code}*' * (len(remaining) - 4) + remaining[-4:]
            return phone_str
        
        if len(cleaned_phone) == 11 and cleaned_phone[0] == '1':
            return cleaned_phone[:3] + '****' + cleaned_phone[7:]
        
        if len(cleaned_phone) >= 8:
            if cleaned_phone.startswith('0') and len(cleaned_phone) >= 10:
                area_code_len = 3 if cleaned_phone[1] in '12' else 4
                area_code = cleaned_phone[:area_code_len]
                local_num = cleaned_phone[area_code_len:]
                if len(local_num) >= 8:
                    return area_code + '****' + local_num[-4:]
            return cleaned_phone[:len(cleaned_phone) - 8] + '****' + cleaned_phone[-4:]
        
        if len(cleaned_phone) >= 4:
            return '*' * (len(cleaned_phone) - 4) + cleaned_phone[-4:]
        
        return phone_str

    @classmethod
    def desensitize_id_card(cls, id_card: Any) -> str:
        """
        身份证号脱敏：出生日期掩码
        规则：
        - 18位身份证：前6位(地区) + 8个* + 后4位
        - 15位身份证：前6位(地区) + 6个* + 后3位
        - 其他长度：不处理或部分掩码
        """
        if cls._is_null_or_empty(id_card):
            return ''
        
        id_str = str(id_card).strip().upper()
        
        if len(id_str) == 18:
            return id_str[:6] + '********' + id_str[14:]
        
        if len(id_str) == 15:
            return id_str[:6] + '******' + id_str[12:]
        
        if len(id_str) > 4:
            return '*' * (len(id_str) - 4) + id_str[-4:]
        
        return id_str

    @classmethod
    def _detect_surname_length(cls, name: str) -> int:
        """
        检测姓氏长度（用于处理复姓）
        返回：1 表示单姓，2 表示复姓
        """
        if len(name) >= 2:
            for surname in cls.CHINESE_SURNAMES:
                if name.startswith(surname):
                    return len(surname)
        return 1

    @classmethod
    def desensitize_name(cls, name: Any) -> str:
        """
        姓名脱敏：智能处理复姓
        规则：
        - 单字名：原样返回（无法脱敏）
        - 两字姓名：保留姓，名掩码（张三 -> 张*）
        - 三字姓名：
          - 单姓：保留首尾（张三丰 -> 张*丰）
          - 复姓：保留复姓+最后一字（欧阳峰 -> 欧*峰 或 欧阳* -> 更好的方式）
        - 四字及以上：
          - 复姓：保留复姓+最后一字，中间掩码（欧阳铁柱 -> 欧阳**柱）
          - 单姓：保留首尾，中间掩码（司马长风 -> 司**风 但司马是复姓，应该是司马**风）
        """
        if cls._is_null_or_empty(name):
            return ''
        
        name_str = str(name).strip()
        
        if len(name_str) <= 1:
            return name_str
        
        surname_len = cls._detect_surname_length(name_str)
        given_name_len = len(name_str) - surname_len
        
        if surname_len == 2 and len(name_str) >= 4:
            surname = name_str[:2]
            last_char = name_str[-1]
            middle_mask = '*' * (len(name_str) - 2)
            return surname + middle_mask + last_char
        
        if len(name_str) == 2:
            return name_str[0] + '*'
        
        if len(name_str) == 3:
            if surname_len == 2:
                return name_str[:2] + '*'
            else:
                return name_str[0] + '*' + name_str[2]
        
        first_char = name_str[0]
        last_char = name_str[-1]
        middle_mask = '*' * (len(name_str) - 2)
        return first_char + middle_mask + last_char

    @classmethod
    def _extract_address_parts(cls, address: str) -> Tuple[str, str]:
        """
        智能提取地址中的行政区划部分
        返回：(行政区划前缀, 剩余详细地址)
        规则：
        - 匹配省/市/区/县行政区划级别
        - 不匹配"园区"、"小区"等非行政区划词中的"区"
        - 遇到"路、街、巷、号、楼、室、园、村、镇"等详细地址标志时停止
        """
        address = address.strip()
        
        for province in cls.PROVINCES:
            if address.startswith(province):
                remaining = address[len(province):]
                city_match = re.match(r'^([^市区]+?(?:市|区|县))', remaining)
                if city_match:
                    city_part = city_match.group(1)
                    remaining_after_city = remaining[len(city_part):]
                    
                    special_district_match = re.match(r'^(工业园区|高新区|经济技术开发区|高新技术产业开发区)', remaining_after_city)
                    if special_district_match:
                        special_part = special_district_match.group(1)
                        prefix = province + city_part + special_part
                        suffix = address[len(prefix):]
                        return prefix, suffix
                    
                    district_match = re.match(r'^([^园路街巷号楼室村镇]+?(?:市|区|县|镇|街道))(?!园区)', remaining_after_city)
                    if district_match:
                        district_part = district_match.group(1)
                        if '园区' not in district_part:
                            prefix = province + city_part + district_part
                            suffix = address[len(prefix):]
                            return prefix, suffix
                    
                    prefix = province + city_part
                    suffix = remaining_after_city
                    return prefix, suffix
                return province, remaining
        
        patterns = [
            r'^(.+?(?:省|自治区|特别行政区))(.+?(?:市|地区|自治州))?(.+?(?:区|县|旗))?',
            r'^(.+?市)(.+?(?:区|县))?',
            r'^(.+?[市区县])',
        ]
        
        for pattern in patterns:
            match = re.match(pattern, address)
            if match:
                prefix = ''.join(g for g in match.groups() if g)
                if len(prefix) >= 2:
                    suffix = address[len(prefix):]
                    if suffix and not re.match(r'^[区市县镇街道]', suffix):
                        return prefix, suffix
        
        stop_patterns = [
            r'^(.*?(?:路|街|巷|号|楼|室|园|村|镇|乡|道))',
        ]
        for pattern in stop_patterns:
            match = re.match(pattern, address)
            if match:
                prefix = match.group(1)
                suffix = address[len(prefix):]
                if prefix and suffix:
                    return prefix, suffix
        
        return address[:4] if len(address) > 4 else address, address[4:] if len(address) > 4 else ''

    @classmethod
    def desensitize_address(cls, address: Any) -> str:
        """
        地址脱敏：智能识别行政区划，保留省市区，掩码详细地址
        规则：
        - 保留省、市、区/县级别
        - 掩码街道、门牌号、房间号等详细信息
        - 示例：
          - 北京市朝阳区建国路88号SOHO现代城A座1001室 -> 北京市朝阳区***
          - 上海市浦东新区张江高科技园区博云路2号 -> 上海市浦东新区***
          - 广东省深圳市南山区科技园路1号 -> 广东省深圳市南山区***
          - 北京市建国路88号 -> 北京市***
          - 朝阳区建国路88号 -> 朝阳区***
        """
        if cls._is_null_or_empty(address):
            return ''
        
        address_str = str(address).strip()
        
        if len(address_str) < 6:
            return address_str
        
        prefix, suffix = cls._extract_address_parts(address_str)
        
        if not suffix:
            return prefix
        
        if prefix and suffix.strip():
            return prefix + '***'
        
        if len(address_str) > 6:
            return address_str[:6] + '***'
        
        return address_str

    def desensitize_field(
        self,
        field_type: str,
        value: Any
    ) -> Tuple[str, Optional[FieldMapping]]:
        """
        根据字段类型进行脱敏
        
        Args:
            field_type: 字段类型
            value: 原始值
        
        Returns:
            Tuple[脱敏后的值, FieldMapping对象]
        """
        if self._is_null_or_empty(value):
            return '', None
        
        original_str = str(value).strip()
        
        temp_mapping = FieldMapping(
            original=original_str,
            desensitized='',
            field_type=field_type
        )
        hash_key = temp_mapping.hash_key
        
        if hash_key in self._value_mappings:
            cached = self._value_mappings[hash_key]
            self._stats[field_type] += 1
            return cached.desensitized, cached
        
        desensitize_methods = {
            'bank_account': self.desensitize_bank_account,
            'phone': self.desensitize_phone,
            'id_card': self.desensitize_id_card,
            'name': self.desensitize_name,
            'address': self.desensitize_address,
        }
        
        method = desensitize_methods.get(field_type)
        if method:
            desensitized = method(original_str)
        else:
            desensitized = original_str
        
        mapping = FieldMapping(
            original=original_str,
            desensitized=desensitized,
            field_type=field_type,
            hash_key=hash_key
        )
        
        self._value_mappings[hash_key] = mapping
        self._stats[field_type] += 1
        
        return desensitized, mapping

    def get_all_mappings(self) -> Dict[str, FieldMapping]:
        """获取所有映射（去重后）"""
        return self._value_mappings.copy()

    def get_stats(self) -> Dict[str, int]:
        """获取统计信息"""
        return dict(self._stats)

    def clear(self) -> None:
        """清空缓存"""
        self._value_mappings.clear()
        self._stats.clear()

    @classmethod
    def restore_field(cls, mapping: FieldMapping) -> str:
        """
        根据映射信息还原原始值
        
        Args:
            mapping: FieldMapping对象
        
        Returns:
            原始值
        """
        return mapping.original if mapping else ''
