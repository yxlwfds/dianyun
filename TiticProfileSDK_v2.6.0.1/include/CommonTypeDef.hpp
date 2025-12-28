// MIT License
//
// Copyright (c) 2022 titic
//
// Permission is hereby granted, free of charge, to any person obtaining a copy
// of this software and associated documentation files (the "Software"), to deal
// in the Software without restriction, including without limitation the rights
// to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
// copies of the Software, and to permit persons to whom the Software is
// furnished to do so, subject to the following conditions:
//
// The above copyright notice and this permission notice shall be included in
// all copies or substantial portions of the Software.
//
// Author(s): titic


#pragma once

#if defined (_WIN32)
#  ifdef TITIC_SDK_DECLSPEC_STATEMENTS
#    ifdef TITIC_SDK_DLL
#      define TITIC_SDK_IMPORT_EXPORT __declspec(dllexport)
#    else
#      define TITIC_SDK_IMPORT_EXPORT __declspec(dllimport)
#    endif
#  else
#      define TITIC_SDK_IMPORT_EXPORT
#  endif /* #  ifndef TITIC_SDK_DECLSPEC_STATEMENTS */
#  if defined (_M_IX86) || defined (__i386__)
#    define TITIC_SDK_CALLTYPE __stdcall
#  else
#    define TITIC_SDK_CALLTYPE /* default */
#  endif
#  ifndef TITIC_SDK_EXTERN_C
#    define TITIC_SDK_EXTERN_C extern "C"
#  endif

#elif defined (__GNUC__) && (__GNUC__ >= 4) && (defined (__linux__) || defined (__APPLE__))
#  define TITIC_SDK_IMPORT_EXPORT __attribute__((visibility("default")))
#  if defined (__i386__)
#    define TITIC_SDK_CALLTYPE __attribute__((stdcall))
#  else
#    define TITIC_SDK_CALLTYPE /* default */
#  endif
#  ifndef TITIC_SDK_EXTERN_C
#    define TITIC_SDK_EXTERN_C extern "C"
#  endif

#else
#  error Unknown platform, file needs adaption
#endif


#ifdef __cplusplus

#include <vector>
#include <memory>
#include <string>
#include <map>
#include <array>

namespace titic {

	/// 客户端选项
	struct ClientOptions {
		/// 服务端地址
		std::string	server_address_;
		/// 服务端口号
		unsigned short server_port_{ 10000 };
	};
	
	/// 浮点类型定义
	using RealType = double;

	/// \brief 轮廓点
	struct TITIC_SDK_IMPORT_EXPORT ProfilePoint {

		/// x坐标
		RealType x;

		/// z坐标
		RealType z;

		/// \return 获取无效值
		static const RealType GetInvalidValue();

		/// \brief 验证x或者z浮点数据是否是无效值
		/// \param value
		/// \return 如果是无效点则返回true，否则返回false
		static bool is_invalid_value(const RealType& value);
	};

	/// \brief 轮廓线
	struct ProfileLine {

		/// 是否是顺序1：顺序，0：逆序
		bool is_order_ = true;
		/// 是否是均匀采样1：均匀，0：非均匀
		bool is_uniform_sample_ = false;	
		/// 分辨率
		double resolution_x_{ 0.0 };
		/// 分辨率
		double resolution_z_{ 0.0 };
		/// 起始x值
		double x_sample_begin_{ 0.0 };
		/// 结束x值
		double x_sample_end_{ 0.0 };
		/// 起始z值
		double z_sample_begin_{ 0.0 };
		/// 结束z值
		double z_sample_end_{ 0.0 };
		/// x方向偏移
		double trans_x_ = 0.0;
		/// z方向偏移
		double trans_z_ = 0.0;
		/// 点集合
		std::vector<ProfilePoint> line_;	
		/// 亮度信息
		std::pair<bool, std::vector<std::uint8_t>> brightness_{ false,{} };
	};

	/// \brief 轮廓帧 
	/// 包含上轮廓以及下轮廓
	struct FrameProfile {
		// 帧ID
		std::uint64_t frame_id_{ 0 };
		// 时间戳
		std::uint64_t time_stamp_{ 0 };
		// 编码戳
		std::uint64_t  encord_stamp_{ 0 };
		// 上轮廓
		std::vector<ProfileLine> top_line_;
		// 下轮廓
		std::vector<ProfileLine> bottom_line_;
	};
	using SFrameProfilePtr = std::shared_ptr<FrameProfile>;

	/// \struct PcInvalidValue 
	struct PcInvalidValue {
		/// 点云整型顶点数组无效值
		static constexpr int16_t InvalidInt16{ 32000 };
		/// 点云浮点顶点数组无效值
		static constexpr RealType InvalidFloatPoint{ 1e9 };
	private:		
		PcInvalidValue() = delete;
	};

	/// \struct	RealPCVertexType
	/// \brief 网格顶点信息 -- 浮点
	struct RealPCVertexType {
		// x坐标
		RealType x_{ PcInvalidValue::InvalidFloatPoint };
		// y坐标
		RealType y_{ PcInvalidValue::InvalidFloatPoint };
		// z坐标
		RealType z_{ PcInvalidValue::InvalidFloatPoint };
	};

	/// \struct RealPCVertexWithRCType
	/// \brief 包含行列索引的顶点坐标信息
	struct RealPCVertexWithRCType : public RealPCVertexType {
		uint16_t row_index_{ 0 };
		uint16_t col_index_{ 0 };
	};

	/// \struct Int16PCVertexType	
	struct Int16PCVertexType {
		// x坐标
		int16_t x_{ PcInvalidValue::InvalidInt16 };
		// y坐标
		int16_t y_{ PcInvalidValue::InvalidInt16 };
		// z坐标
		int16_t z_{ PcInvalidValue::InvalidInt16 };
	};

	/// \struct FramePointCloud
	/// \brief 点云数据结构	
	struct FramePointCloud {

		/// 帧ID
		uint64_t frame_id_{ 0 };

		/// \enum PointCloudSequenceType
		/// \brief 点云组内的点云顺序类型
		enum class PointCloudSequenceType : uint8_t {
			None = 0,										//无
			Start_Point_Cloud = 0x01,						//起始点云
			Middle_Point_Cloud = 0x04,						//中间点云
			End_Point_Cloud_Total_Count_One = 0x10,			//结束点云 组内点云总数=1
			End_Point_Cloud_Total_Count_Two = 0x20,			//结束点云 组内点云总数=2
			End_Point_Cloud_Total_Count_Beyond_Two = 0x30	//结束点云 组内点云总数>2
		};

		/// <pre>
		/// std::tuple<		 点云组信息
		///		std::string, 点云组guid
		///		uint8_t,	 组内点云的顺序类型 0x01-起始点云, 0x04-中间点云, 0x10 0x20 0x30-结束点云
		///					 	--bit 0-1 表示起始点云的类型，目前只有1种类型 01
		///					 	--bit 2-3 表示中间点云的类型，目前只有1种类型 01
		///					 	--bit 4-7 表示结束点云的类型，目前有3种类型 01-组内点云总数=1，10-组内点云总数=2，11-组内点云总数>2
		///		uint64_t	 组内点云帧计数值（从1开始），当点云类型是结束点云时，该值也即当前点云组内的点云总个数
		/// </pre>
		std::tuple<std::string, PointCloudSequenceType, uint64_t> group_info_;

		/// 是否是均匀采样
		bool uniform_point_cloud_{ true };
		/// 点云列数
		uint16_t cols_{ 0 };
		/// 点云行数
		uint16_t rows_{ 0 };
		/// 均匀情况下表示x方向分辨率,非均匀情况下表示x轴向的数值精度
		RealType resolution_x_{ 0. };
		/// 均匀情况下表示y方向分辨率，非均匀情况下表示y轴向的数值精度
		RealType resolution_y_{ 0. };
		/// 均匀情况下表示z方向分辨率，非均匀情况下表示z轴向的数值精度
		RealType resolution_z_{ 0. };
		/// x方向采样起始
		RealType sample_begin_x_{ 0. };
		/// x方向采样结束
		RealType sample_end_x_{ 0. };
		/// y方向采样开始
		RealType sample_begin_y_{ 0. };
		/// y方向采样结束
		RealType sample_end_y_{ 0. };
	    /// 样件侦测模式下 样件y偏移值
		RealType trans_y_{ 0. };
		/// z方向采样开始
		RealType sample_begin_z_{ 0. };
		/// z方向采样结束
		RealType sample_end_z_{ 0. };
		// 点云Z偏移
		RealType trans_z_ = { 0. };
		/// x角度
		RealType seta_x_{ 0. };
		/// y角度
		RealType seta_y_{ 0. };
		/// z角度
		RealType seta_z_{ 0. };
		/// 顶点数据 -- 非均匀、 16bit整数
		std::vector<Int16PCVertexType> vertex_16bit_;
		/// 顶点数据 -- 非均匀模式、浮点
		std::vector<RealPCVertexType> vertex_real_;
		/// 顶点数据 -- 均匀、16bit整数
		std::vector<int16_t> uniform_vertex_16bit_;
		// 顶点数据 -- 均匀、浮点
		std::vector<RealType> uniform_vertex_real_;
		/// 是否包含亮度信息
		bool has_brightness_{ false };
		/// 亮度数据
		std::vector<uint8_t>                   brightness_;
		/// 是否包含三角网格结构
		bool mesh_struct_{ false };
		//  三角网顶点数据 -- 不包含无效点
		std::vector<RealPCVertexType> mesh_vertex_real_;
		//  三角网顶点数据(包含行列信息) -- 不包含无效点
		std::vector<RealPCVertexWithRCType> mesh_vertex_with_rc_real_;
		/// 三角网索引数据
		std::vector<std::tuple<uint32_t, uint32_t, uint32_t>> mesh_face_;
		/// 网格亮度
		std::vector<uint8_t>                   mesh_brightness_;
	};
	using  SFramePointCloudPtr = std::shared_ptr<FramePointCloud>;

	/// \struct FrameMulitPointCloud
	/// \brief 多点云数据结构			
	struct FrameMultiPointCloud {
		/// 点云数据帧
		std::vector<SFramePointCloudPtr> multi_point_cloud_;
	};
	using SFrameMultiPointCloudPtr = std::shared_ptr<FrameMultiPointCloud>;

	/// \struct FrameImage
	/// \brief 影像数据
	struct FrameImage {
		/// 影像buffer
		std::vector<uint8_t> pixs_;
		/// 影像宽度
		uint16_t image_width_{ 0 };
		/// 影像高度 
		uint16_t image_height_{ 0 };
		/// 通道数量
		uint8_t channel_count_{ 0 };
	};
	using SFrameImagePtr = std::shared_ptr<FrameImage>;


	/// \struct BlockData
	/// \brief 测量工具输出的块数据
	///   相比于测量工具的输出参数（每个输出参数都是一个浮点数值）而言，块数据较为复杂
	///   且没有统一的格式，比如3D点集合等
	struct BlockData {

		/// \enum Type
		/// \brief 类型
		enum class Type : uint8_t {
			/// 无
			None,
			/// 3D点集
			Point3DSet
		};

		/// 名称
		std::string name_;

		/// 类型
		Type type_{ Type::None };

		/// \brief 构造函数
		/// \param type
		explicit BlockData(Type type) 
		:type_(type){}

		/// 默认析构函数
		virtual ~BlockData() = default;
	};
	using SBlockDataPtr = std::shared_ptr<BlockData>;

	/// \struct Point3DBlockData
	/// \brief 测量数据 -- 3D点集
	struct Point3DBlockData final : public BlockData {

		/// \brief 构造函数
		Point3DBlockData()
			: BlockData(Type::Point3DSet) {}

		/// 点集
		std::vector<std::tuple<RealType, RealType, RealType>> points_;

	};

	/// \struct ToolsBlockDataList
	/// \brief 测量工具对应的BlockData集合
	struct ToolsBlockDataList {

		/// <pre>
		///  	  std::map<size_t,          std::vector<SBlockDataPtr>>
		///             测量工具索引			测量工具中BlockData集合
		/// </pre>
		std::map<size_t, std::vector<SBlockDataPtr>> data_;
		/// 帧ID
		uint64_t frame_id_{ 0 };
	};
	using SToolsBlockDataListPtr = std::shared_ptr<ToolsBlockDataList>;


	

	/// \class IFrameCallbackInterface 
	/// \breif 帧回调接口
	class IFrameCallbackInterface {
	public:
		/// \brief 轮廓帧回调触发
		/// \param frame_ptr 		
		/// \note 同步回调，本次回调不结束，下次回调不会进来
		virtual void frame_trigger(SFrameProfilePtr frame_ptr) = 0;

		/// \brief 点云帧回调
		/// \param frame_ptr 
		/// \note 该回调为异步回调，要特别注意数据同步问题
		virtual void frame_trigger(SFramePointCloudPtr frame_ptr) = 0;

		/// \brief 影像帧回调
		/// \param frame_ptr 
		/// \note 同步回调，本次回调不结束，下次回调不会进来
		virtual void frame_trigger(SFrameImagePtr frame_ptr) = 0;

		/// \brief 测量输出块数据回调
	    /// \param frame_ptr 
	    /// \note 同步回调，本次回调不结束，下次回调不会进来
		virtual void frame_trigger(SToolsBlockDataListPtr frame_ptr) = 0;
	};

	/// \struct	ContorlRetInfo
	/// \brief 控制命令发出后，传感器返回的信息	
	struct ContorlRetInfo {
		/// 控制指令的guid
		std::string control_cmd_guid_;
		/// 错误代码 0 标识无错误
		uint16_t error_code_{ 0 };		
	};
	using SContorlRetInfoPtr = std::shared_ptr<ContorlRetInfo>;

	/// \class IControlInfoBase
	/// \brief 控制信息基类
	class TITIC_SDK_IMPORT_EXPORT IControlInfoBase {
	public:
		/// 控制指令guid
		virtual const char* GetGuid() const = 0;
	public:
		/// \breif 构造函数
		IControlInfoBase() = default;

		/// \brief 析构函数
		virtual ~IControlInfoBase() = default;
	};

	/// \class PlayStateControl 
	/// \brief 播放控制
	/// \note 
	///	IContorlRetInfo::error_code_
	///	 0 代表执行成功
	///  1 代表执行失败
	class TITIC_SDK_IMPORT_EXPORT  PlayStateControl final : public IControlInfoBase {
	public:
		/// 是否播放
		bool play_{ false };

	protected:
		/// \copydoc IControlInfoBase::GetGuid		 
		virtual const char* GetGuid() const override;
	};

	/// \class SoftTriggerControl
	/// \brief 软件触发控制
	/// \note 
	///   IContorlRetInfo::error_code_ 
	///	  0 代表执行成功
	///   1 代表当前不是软件触发模式
	///   2 代表软件触发执行失败		
	class TITIC_SDK_IMPORT_EXPORT SoftTriggerControl final : public IControlInfoBase{
	protected:
		/// \copydoc IControlInfoBase::GetGuid		 
	   virtual const char* GetGuid() const override;
	};


	/// \class SwitchJobControl
	/// \brief 切换作业
	/// \note 
	///   IContorlRetInfo::error_code_ 
	///	  0 代表执行成功
	///   1 作业索引不存在
	///   2 切换失败		
	class TITIC_SDK_IMPORT_EXPORT SwitchJobControl final : public IControlInfoBase{
	protected:
		/// \copydoc IControlInfoBase::GetGuid		 
	   virtual const char* GetGuid() const override;
	public:
		/// 作业索引
		size_t job_index_{ 0 };
	};


	/// \class IOLevelSignalControl
	/// \brief 电平触发控制
	/// \note 
	///   IContorlRetInfo::error_code_ 	
	class TITIC_SDK_IMPORT_EXPORT IOLevelSignalControl final : public IControlInfoBase{
	protected:
		/// \copydoc IControlInfoBase::GetGuid		 
	   virtual const char* GetGuid() const override;
	public:
		/// IO 通道（0 或者 1）
		size_t io_channel_{ 0 };
	};


	/// \class RebootSensorControl
	/// \brief 重启传感器控制			
	class TITIC_SDK_IMPORT_EXPORT RebootSensorControl final : public IControlInfoBase{
	protected:
		/// \copydoc IControlInfoBase::GetGuid		 
	   virtual const char* GetGuid() const override;
	};


	/// \class FramePeriodControl
	/// \brief 帧周期控制指令		
	/// \note 
	///   IContorlRetInfo::error_code_ 
	///	  0 代表执行成功
	///   1 代表当前不是 点云-自由长度-软件控制 选项			
	class TITIC_SDK_IMPORT_EXPORT FramePeriodControl final : public IControlInfoBase{
	public:
		/// true 代表开始，false为结束
		bool toggle_{ false };
	protected:
		/// \copydoc IControlInfoBase::GetGuid		 
	   virtual const char* GetGuid() const override;
	};


	/// \class LaserStateControl 
	/// \brief 激光状态控制
	/// \note 
	///	IContorlRetInfo::error_code_
	///	 0 代表执行成功
	///  1 代表执行失败
	class TITIC_SDK_IMPORT_EXPORT  LaserStateControl final : public IControlInfoBase{
	public:
		/// 0 常规状态： 触发一次点亮一次
		/// 1 常亮状态： 激光器一直亮着，不收触发控制
		/// 2 关闭状态： 无论是否触发，激光器都不亮
		uint8_t state_{ 0 };

	protected:
		/// \copydoc IControlInfoBase::GetGuid		 
		virtual const char* GetGuid() const override;
	};

	/// \class CameraExposeControl 
	/// \brief 相机曝光控制
	/// \note 
	///	IContorlRetInfo::error_code_
	///	 0 代表执行成功
	///  1 代表执行失败
	class TITIC_SDK_IMPORT_EXPORT  CameraExposeControl final : public IControlInfoBase{
	public:
		/// 相机曝光值，单位是us
		uint32_t expose_value_{ 100 };

	protected:
		/// \copydoc IControlInfoBase::GetGuid		 
		virtual const char* GetGuid() const override;
	};

	/// \class PointCloudLengthControl 
	/// \brief 点云长度控制
	/// \note 
	///	IContorlRetInfo::error_code_
	///	 0 代表执行成功
	///  1 代表执行失败（非固定长度或者自由长度时，执行会失败）
	class TITIC_SDK_IMPORT_EXPORT  PointCloudLengthControl final : public IControlInfoBase{
	public:
		/// 点云长度
		double pc_len_{ 10.0 };

	protected:
		/// \copydoc IControlInfoBase::GetGuid		 
		virtual const char* GetGuid() const override;
	};

	/// \class ExtTriggerControl 
	/// \brief 外部触发使能控制
	/// \note 
	///	IContorlRetInfo::error_code_
	///	 0 代表执行成功
	class TITIC_SDK_IMPORT_EXPORT  ExtTriggerControl final : public IControlInfoBase{
	public:
		/// 外部触发使能
		bool enable_{ false };

	protected:
		/// \copydoc IControlInfoBase::GetGuid		 
		virtual const char* GetGuid() const override;
	};

	/// \class ScanModeControl 
	/// \brief 扫描模式控制
	/// \note 
	///	IContorlRetInfo::error_code_
	///	 0 代表执行成功
	class TITIC_SDK_IMPORT_EXPORT  ScanModeControl final : public IControlInfoBase{
	public:
		/// 扫描模式 0 影像模式 1 轮廓模式 2 点云模式
		int scan_mode_{ 1 };

	protected:
		/// \copydoc IControlInfoBase::GetGuid		 
		virtual const char* GetGuid() const override;
	};

	/// \class ScanFPSControl 
	/// \brief 扫描帧率控制
	/// \note 
	///	IContorlRetInfo::error_code_
	///	 0 代表执行成功
	class TITIC_SDK_IMPORT_EXPORT  ScanFPSControl final : public IControlInfoBase{
	public:
		/// 扫描帧率
		float scan_fps_{ 100.0 };

	protected:
		/// \copydoc IControlInfoBase::GetGuid		 
		virtual const char* GetGuid() const override;
	};

	/// \class TriggerSourceControl 
	/// \brief 触发源控制
	/// \note 
	///	IContorlRetInfo::error_code_
	///	 0 代表执行成功
	class TITIC_SDK_IMPORT_EXPORT  TriggerSourceControl final : public IControlInfoBase{
	public:
		///触发源 0 时间触发，1 编码器触发 ，2 外部触发 , 3 软件触发
		int trigger_source_{ 0 };

	protected:
		/// \copydoc IControlInfoBase::GetGuid		 
		virtual const char* GetGuid() const override;
	};

	struct RoiInfo
	{
		// 3:保存 4:重置
		int type_{ 0 };
		// {x范围, z范围, x起点, z起点}
		std::array<double, 4> roi_{};
	};

	/// \class ScanRoiControl 
	/// \brief Roi控制
	/// \note 
	///    IContorlRetInfo::error_code_
	///     0 代表执行成功
	///  1 代表执行失败
	class TITIC_SDK_IMPORT_EXPORT  ScanRoiControl final : public IControlInfoBase {
	public:
		/// Roi信息
		RoiInfo roi_info_;

	protected:
		/// \copydoc IControlInfoBase::GetGuid         
		virtual const char* GetGuid() const override;
	};

	/// \class IControlInfoMakerInterface	
	class IControlInfoMakerInterface {
	public:
		/// 构造函数
		IControlInfoMakerInterface() = default;

		/// 析构函数
		virtual ~IControlInfoMakerInterface() = default;

	public:
		/// \breif 创建控制指令
		/// \return 如果返回的指针为null,则代表不进行任何控制
		virtual std::unique_ptr<IControlInfoBase> make_control_info() = 0;

		/// \brief 设备连接上后执行一次控制指令
		/// \return 如果返回的指针为null,则代表不进行任何控制
		virtual std::unique_ptr<IControlInfoBase> make_once_control_after_connect() = 0;

		/// \brief 发送结果回调 
		/// \return result为true，代表发送成功，否则失败
		virtual void send_result_call_back(bool result) = 0;
	};

	/// \class ISdkNotifyInterface
	/// \brief sdk通告接口	
	class ISdkNotifyInterface {

	public:
		/// \brief 通告所有可用设备
		/// \param all_device 
		/// \note 
		///  <pre>
		///		std::vector<std::pair<std::string,   std::string >>
		///							     IP 地址        设备ID
		///  </pre>
		virtual void notify_all_available_device(const std::vector<std::pair<std::string, std::string>>& all_device) = 0;


		/// \brief 通告控制命令返回执行后传感器返回的相关信息
		/// \param 	con_ret_info
		/// \note  
		///		ContorlRetInfo::control_cmd_guid_ 控制命令对应的guid
		///     ContorlRetInfo::error_code_ 错误码的具体含义需要参考相关的控制命令
		virtual void notify_control_cmd_ret_info(SContorlRetInfoPtr con_ret_info) = 0;
	};

	/// \class IClientConnectStateNotifyInterface
	/// \brief 客户端链接状态通告接口
	class IClientConnectStateNotifyInterface {

	public:
		/// \brief 链接状态通告
		/// \param connect_state		
		virtual void connect_state_notify(bool connect_state) = 0;
	};
}

#endif

#ifdef TITIC_SDK_EXTERN_C


#ifndef TITIC_SDK_USER_DEFINED_TYPES	

#  if defined(_WIN32)
		/*  不低于VS2010   */
#    if defined(_MSC_VER) && _MSC_VER >= 1600 
#      include <stdint.h>
#    elif !defined _STDINT_H && !defined _STDINT
typedef unsigned char uint8_t;
typedef __int32 int32_t;
typedef unsigned __int32 uint32_t;
typedef unsigned __int64 uint64_t;
#    endif
#  else
#    include <stdint.h>
#  endif

#endif /* TITIC_SDK_USER_DEFINED_TYPES */

#include <stddef.h>

#ifdef __cplusplus
TITIC_SDK_EXTERN_C{
namespace titic {
#endif

	/// \enum  ECallRetCode
	/// \breif 函数调用返回的错误
	enum ECallRetCode_ {
		/// 成功
		RET_ERR_SUCCESS = 0,
		/// 失败
		RET_ERR_ERROR = -1001,	
		/// 无效的参数
		RET_ERR_INVALID_PARAMETER = -1002,
		/// 开辟的buffer尺寸太小，不足以装载相关的数据
		RET_ERR_BUFFER_TOO_SMALL = -1003,
		/// 为找到客户端id
		RET_ERR_CLIENT_NOT_FOUND = -1004,
	};
	typedef enum ECallRetCode_ ECallRetCode;

	/// \enum EPointCloudConfigOpt 
	enum EPointCloudConfigOpt_ {
		/// 无
		NONE = 0,
		// 16bit顶点数据转换为float数据
		UINT8_TO_REAL_DATA = 1ull << 1,
		// 移除无效点，并且生成三角面片
		GEN_MESH_FACE_INFO = UINT8_TO_REAL_DATA | (1ull << 2),
		// 移除无效点，并且生成具有行列信息的顶点集合（不包含三角面片信息）
		GEN_MESH_VERTEX_SET_INFO = UINT8_TO_REAL_DATA | (1ull << 3)
	};
	typedef  enum EPointCloudConfigOpt_	 EPointCloudConfigOpt;

	/* C API */
#   define TITIC_SDK_API TITIC_SDK_IMPORT_EXPORT ECallRetCode TITIC_SDK_CALLTYPE

#   define TITIC_SDK_API_INT TITIC_SDK_IMPORT_EXPORT int TITIC_SDK_CALLTYPE

#ifdef __cplusplus
}
}
#endif

#endif
