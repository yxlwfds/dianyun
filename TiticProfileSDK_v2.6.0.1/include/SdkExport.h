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

#include "CommonTypeDef.hpp"

#ifdef __cplusplus

namespace titic {

	/// 获取版本号		
	TITIC_SDK_IMPORT_EXPORT const std::string& get_version();

	/// \class SdkNotifyClient
	/// \brief 状态通告客户端
	class TITIC_SDK_IMPORT_EXPORT SdkNotifyClient : public IClientConnectStateNotifyInterface {

		/// 友元声明
		friend class SdkNotifyClientPrivate;
	public:
		/// \struct NotifyClientOptions
		/// \brief 通告客户端选项设置
		struct NotifyClientOptions final: public ClientOptions {

			/// \enum  ENotifyConfigOpt
			/// \brief 通告自定义配置项
			enum class ENotifyConfigOpt : uint64_t {
				/// 无
				NONE = 0,
				/// 通告所有可用的设备列表
				/// SDK会自动对所有可用设备进行广播监听
				/// 该监听会导致传感器配置端无法更新设备列表			
				NOTIFY_AVAILABLE_DEVICE_LIST = 1ull << 1,
				/// 通告控制命令执行后，传感器的返回信息
				NOTIFY_CONTROL_CMD_RET_INFO = 1ull << 2
			};

			ENotifyConfigOpt notify_config_opt_{ ENotifyConfigOpt::NOTIFY_CONTROL_CMD_RET_INFO };

			/// 通告回调 -- 为nullptr 时候不执行
			/// 如果不为nullptr,需要确保SdkNotifyClient 实例销毁之前一直有效						
			std::shared_ptr<ISdkNotifyInterface> notify_cb_;
		};
	public:
		/// \brief 构造函数
		/// \param opt 
		SdkNotifyClient(const NotifyClientOptions& opt);

		/// 析构函数
		virtual ~SdkNotifyClient();

	public:
		/// \breif 初始化客户端
		void init_client();

		/// 执行客户端循环体
		/// \note 调用该函数前，一定先调用init_client
		void run_client();

		/// \copydoc IClientConnectStateNotifyInterface::connect_state_notify
		virtual void connect_state_notify(bool connect_state) override;

		/// \breif 反初始化客户端
		void unit_client();

	private:
		std::shared_ptr<class SdkNotifyClientPrivate> imp_;
	};

	/// \class SdkDataClient
	/// \breif SDK 数据客户端	
	class TITIC_SDK_IMPORT_EXPORT SdkDataClient : public IClientConnectStateNotifyInterface {
		/// 友元声明
		friend class SdkDataClientImpPrivate;
	public:
		/// \struct DataClientOptions
		/// \brief 数据客户端选项设置
		struct DataClientOptions final : public ClientOptions {
			/// 帧回调 -- 为nullptr 时候不执行
			/// 如果不为nullptr,需要确保SdkDataClient 实例销毁之前一直有效
			std::shared_ptr<IFrameCallbackInterface> frame_cb_;

			/// \enum  EPointCloudConfigOpt
			/// \brief 点云自定义配置项
			enum class EPointCloudConfigOpt : uint64_t {
				/// 无
				NONE = 0,
				// 16bit顶点数据转换为float数据
				UINT8_TO_REAL_DATA	 = 1ull << 1,			
				// 移除无效点，并且生成三角面片
				GEN_MESH_FACE_INFO   = UINT8_TO_REAL_DATA | (1ull << 2),
				// 移除无效点，并且生成具有行列信息的顶点集合（不包含三角面片信息）
				GEN_MESH_VERTEX_SET_INFO = UINT8_TO_REAL_DATA | (1ull << 3)
			};	

			EPointCloudConfigOpt point_cloud_opt_{ EPointCloudConfigOpt::NONE };
		};
	public:
		/// \breif 构造函数
		/// \param opt 	客户端选项
		SdkDataClient(DataClientOptions&& opt);

		/// \breif 构造函数
		/// \param opt 	客户端选项
		SdkDataClient(const DataClientOptions& opt);

		/// 析构函数
		virtual ~SdkDataClient();

	public:
		/// \breif 初始化客户端
		void init_client();

		/// 执行客户端循环体
		/// \note 调用该函数前，一定先调用init_client
		void run_client();

		/// \copydoc IClientConnectStateNotifyInterface::connect_state_notify
		virtual void connect_state_notify(bool connect_state) override;

		/// \brief 设置心跳间隔
		/// \param value 心跳间隔，单位是秒
		/// \note 该数值必须大于1
		void set_heartbeat_interval(std::uint8_t value);

		std::uint8_t get_heartbeat_interval();

		/// \breif 反初始化客户端
		void unit_client();
	private:
		std::shared_ptr<class SdkDataClientImpPrivate> imp_;		
	};

	/// \class SdkControlClient
	/// \brief SDK 控制客户端
	class TITIC_SDK_IMPORT_EXPORT SdkControlClient : public IClientConnectStateNotifyInterface {
		/// 友元声明
		friend class SdkControlClientImpPrivate;
	public:
		/// \struct DataClientOptions
		/// \brief 数据客户端选项设置
		struct ControlClientOptions final : public ClientOptions {
			/// 控制指令回调
			std::shared_ptr<IControlInfoMakerInterface> control_cb_;
		};

	public:
		/// \breif 构造函数
		/// \param opt 	客户端选项
		SdkControlClient(ControlClientOptions&& opt);

		/// \breif 构造函数
		/// \param opt 	客户端选项
		SdkControlClient(const ControlClientOptions& opt);

		/// 析构函数
		virtual ~SdkControlClient();

	public:
		/// \breif 初始化客户端
		void init_client();

		/// 执行客户端循环体
		/// \note 调用该函数前，一定先调用init_client
		void run_client();

		/// \copydoc IClientConnectStateNotifyInterface::connect_state_notify
		virtual void connect_state_notify(bool connect_state) override;

		/// \breif 反初始化客户端
		void unit_client();
	private:
		std::shared_ptr<class SdkControlClientImpPrivate> imp_;
	};


	/// \class SdkSoftControlAndDataReciveClient
	/// \brief SDK 软件控制与数据获取的客户端	
	class TITIC_SDK_IMPORT_EXPORT SdkSoftControlAndDataReciveClient {

		/// 友元声明
		friend class SdkSoftControlAndDataReciveClientImpPrivate;
		friend class RawPtrManagerPrivate;
	public:
		/// \brief 构造函数
		/// \param 	ip_address 传感器IP地址
		/// \param point_cloud_opt 点云选项设置
		SdkSoftControlAndDataReciveClient(const char * ip_address,
			SdkDataClient::DataClientOptions::EPointCloudConfigOpt point_cloud_opt =
			SdkDataClient::DataClientOptions::EPointCloudConfigOpt::NONE,
			unsigned short control_port = 10061,
			unsigned short data_port = 10062,
			unsigned short notify_port = 10063);

		/// \breif 析构函数
		virtual ~SdkSoftControlAndDataReciveClient();

	public:

		/// \brief 初始化客户端
		/// \return 如果成功，则返回true,否则返回false
		/// \note 该函数调用过后，需要调用await_cients_connect_to_server来确保
		///  所有的客户端都已经成功连接上服务端
		bool init_client();

		/// \brief 重新链接到服务端
		/// \note 该函数调用过后，需要调用await_cients_connect_to_server来确保
		/// 所有的客户端都已经成功连接上服务端
		void reconnect_to_server();

		/// \breif 等待客户端链接上服务器
		/// \param seconds 最长等待时间（秒）,如果该数值为0，则直接返回
		/// \return 	 std::pair< bool,          uint64_t>
		///                       是否成功		  链接状态码
		std::pair<bool,uint64_t> wait_cients_connect_to_server(uint8_t seconds);


		/// \brief 获取链接状态
		/// \return  std::pair< bool,          uint64_t>
		///                  是否链接成功     链接状态码
		/// <note>
		///		控制通道  1ull << 0
		///		数据通道  1ull << 1
		///		通告通道  1ull << 2
		///		链接状态码 = 控制通道 | 数据通道 | 通告通道
		/// </note>
		std::pair<bool, uint64_t> get_connect_state();

		/// \brief 设置数据服务心跳检测周期
		/// \param value 单位是秒		
		void  set_data_server_heartbeat_interval(std::uint8_t value);

		/// 获取DataServer心跳检测周期
		std::uint8_t get_data_server_heartbeat_interval();

		
		/// \brie 启动扫描
		/// \return 如果成功，返回true，否则返回false
		bool start_scan();

		/// \brief 结束扫描
		/// \return 如果成功，返回true，否则返回false
		bool stop_scan();

		/// \brief 通过索引来进行作业切换控制
		/// \param job_index 作业索引,从0开始
		/// \return 如果成功，返回true，否则返回false
		/// \note 根据作业的复杂情况，作业切换生效的时间跟作业的具体设置有很大关系
		///    强烈建议调用过 \sa switch_job_by_index 函数后调用 try_get_cmd_exc_notify_state(ECmdExcType::SWITCH_JOB)
		///    来确认作业切换已经完成
		bool switch_job_by_index(size_t job_index);

		/// \brief 执行一次软件触发
		/// \return 成功，返回true，否则返回false
		bool exc_soft_trigger();
	
		/// \brief 开始点云扫描帧周期
		/// \note 只有在"自由长度模式-软件控制"模式下才会响应该操作
		/// \return 成功，返回true，否则返回false
		bool frame_period_start();

		/// \breif 结束点云扫描帧周期
		/// \return 成功，返回true，否则返回false
		bool frame_period_end();

		/// \brief 重启传感器
		void reboot_sensor();

		/// \brief 设置相机曝光值
		/// \param exposeValue 曝光值，单位是us
		/// \return 成功返回true，否则返回false
		bool set_camera_exposure_value(size_t exposeValue);

		/// \brief 设置激光器状态
		/// \param state 激光器状态
		/// \return 成功返回true，否则返回false
		/// \note 关于激光器状态
		///		0 常规状态: 触发一次点亮一次
		///		1 常亮状态: 激光器一直亮着，不收触发控制
		///		2 关闭状态: 无论是否触发，激光器都不亮
		bool SetLaserState(uint8_t state);

		/// \brief 触发IO电平输出
		/// \param io_channel IO通道(0 或者 1)
		/// \return 成功返回true，否则返回false
		bool TriggerIOLevelSignal(std::uint8_t io_channel);

		/// \brief 设置点云长度
		/// \param pc_len 点云长度
		/// \return 成功返回true，否则返回false
		bool SetPointCloudLength(double pc_len);

		/// \brief 设置外部触发使能
		/// \param enable 外部触发使能
		/// \return 成功返回true，否则返回false
		bool SetExtTrigger(bool enable);

		/// \brief 设置扫描模式
		/// \param scan_mode 扫描模式 0 影像模式 1 轮廓模式 2 点云模式
		/// \return 成功返回true，否则返回false
		bool SetScanMode(int scan_mode);

		/// \brief 设置扫描帧率
		/// \param scan_fps 帧率
		/// \return 成功返回true，否则返回false
		bool SetScanFps(float scan_fps);

		/// \brief 触发源设置
		/// \param trigger_source 触发源 0 时间触发，1 编码器触发 ，2 外部触发 , 3 软件触发
		/// \return 成功返回true，否则返回false
		bool SetTriggerSource(int trigger_source);

		/// \brief roi操作
		/// \param type roi操作类型 3:保存 4:重置
		/// \param range_x x范围
		/// \param range_z z范围
		/// \param start_x x起点
		/// \param start_z z起点
		/// \return 成功返回true，否则返回false
		bool SetScanRoi(int type, double range_x, double range_z, double start_x, double start_z);

		/// \breif 在指定时间内尝试获取影像
		/// \param timeout_usecs 微妙， 0则立刻返回，负数则无限期阻塞等待
		/// \return
		///				  std::pair<bool,					std::vector<SFrameImagePtr>> 
		///					   是否成功取得数据				轮廓指针集合,first为true时候
		std::pair<bool, std::vector<SFrameImagePtr>> try_get_image(std::int64_t timeout_usecs);


		/// \breif 在指定时间内尝试获取轮廓
		/// \param timeout_usecs 微妙， 0则立刻返回，负数则无限期阻塞等待
		/// \return
		///				  std::pair<bool,					std::vector<SFrameProfilePtr>> 
		///					   是否成功取得数据				轮廓指针集合,first为true时候
		std::pair<bool, std::vector<SFrameProfilePtr>> try_get_prifile(std::int64_t timeout_usecs);


		/// \breif 在指定时间内尝试获取点云
		/// \param timeout_usecs 微妙， 0则立刻返回，负数则无限期阻塞等待
		/// \return
		///				  std::pair<bool,					std::vector<SFramePointCloudPtr>> 
		///					   是否成功取得数据				点云指针集合,first为true时候
		std::pair<bool, std::vector<SFramePointCloudPtr>> try_get_point_cloud(std::int64_t timeout_usecs);

		struct IReturnRawPtr {
			IReturnRawPtr() = default;
			virtual ~IReturnRawPtr() = default;
		};

		/// \struct  PointCloudInfo
		struct PointCloudInfo : public IReturnRawPtr {
			bool get_result_{false};
			FramePointCloud** point_cloud_ptr_{ nullptr };
			std::uint64_t point_cloud_count_{ 0 };
			~PointCloudInfo() {
				delete[]  point_cloud_ptr_;
			}
		};

		/// \ref  try_get_point_cloud
		PointCloudInfo * try_get_point_cloud_return_raw_ptr(std::int64_t timeout_usecs);


		/// \struct ImageInfo
		struct ImageInfo : public IReturnRawPtr {
			bool get_result_{ false };
			FrameImage** frame_image_ptr_{ nullptr };
			std::uint64_t frame_image_count_{ 0 };
			~ImageInfo() {
				delete[]  frame_image_ptr_;
			}
		};

		/// \ref  try_get_image
		ImageInfo* try_get_image_return_raw_ptr(std::int64_t timeout_usecs);


		/// 释放内存
		void release_raw_ptr(IReturnRawPtr* ptr);


		/// \breif 在指定时间内尝试获取测量工具输出的BlockData
		/// \param timeout_usecs 微妙， 0则立刻返回，负数则无限期阻塞等待
		/// \return
		///				  std::pair<bool,					std::vector<SToolsBlockDataListPtr>> 
		///					   是否成功取得数据				 测量工具BlockData指针集合,first为true时候
		std::pair<bool, std::vector<SToolsBlockDataListPtr>> try_get_tools_block_data(std::int64_t timeout_usecs);

		/// \brief 执行命令类型
		enum class ECmdExcType : uint8_t {
			/// 扫描状态控制
			SCAN_STATE_CONTROL,
			/// 帧周期控制														
			CMD_FRAME_PERIOD_CONTROL,		
			/// 软件触发
			SOFT_CONTROL,
			/// 切换作业
			SWITCH_JOB,
			/// 曝光设置
			CAMERA_EXPOSURE,
			/// 激光器状态设置
			LASER_STATE,
			/// IO 电平脉冲设置
			IO_LEVEL_SIGNAL_TRIGGER,
			/// 点云长度设置
			POINT_CLOUD_LENGTH_SETTING,
			/// 外部触发设置
			EXT_TRIGGER_SETTING,
			/// 扫描模式设置
			SCAN_MODE_SETTING,
			/// 扫描帧率设置
			SCAN_FPS_SETTING,
			/// 触发源设置
			TRIGGER_SOURCE_SETTING,
			/// ROI设置
			SCAN_ROI_SETTING
		};

		/// \breif 尝试确认指定类型的命令在指定时间内是否已经返回
		/// \param cmd_type  命令类型
		/// \param timeout_usecs   微妙， 0则立刻返回，负数则无限期阻塞等待
		/// \note  如果服务端已经执行完命令且会返回到客户端，则返回true，否则返回false 
		bool try_get_cmd_exc_notify_state(ECmdExcType cmd_type,std::int64_t timeout_usecs = 6);


		/// \breif 反初始化客户端
		/// \note 对象销毁前，调用
		void unit_client();

	private:
		std::shared_ptr<class SdkSoftControlAndDataReciveClientImpPrivate> imp_;

		std::shared_ptr<class RawPtrManagerPrivate> raw_ptr_imp_;
		
	};

}

#endif


#ifdef TITIC_SDK_EXTERN_C

#ifdef __cplusplus
TITIC_SDK_EXTERN_C{
	namespace titic {
#endif

		/// \brief 获取版本号
		/// \param buffer_ptr 调用层开辟空间，如果该参数为NULL,则不进行buffer填充
		/// \param data_size  版本号字符串长度，包含'\0'
		/// \return RET_ERR_SUCCESS 成功 GC_ERR_ERROR失败
		/// \note 线程安全
		TITIC_SDK_API get_version(char* buffer_ptr, size_t* data_size);


		/// \brief 初始化软件控制以及数据接口客户端
		/// \param ip_address 传感器IP地址
		/// \param pc_config 点云配置属性
		/// \return RET_ERR_SUCCESS 成功 GC_ERR_ERROR失败
		/// \note 非线程安全函数
		TITIC_SDK_API init_soft_control_and_data_rec_client(const char* ip_address, const EPointCloudConfigOpt pc_config);

		/// \brief 创建客户端连接
		/// \param ip_address 传感器IP地址
		/// \param pc_config 点云配置属性
		/// \return -1: ip_address为空
		/// \return 0: 无效id
		TITIC_SDK_API_INT add_client(const char* ip_address, const EPointCloudConfigOpt pc_config, uint16_t control_port, uint16_t data_port, uint16_t notify_port);

		/// \brief 重新链接到服务端
		/// \note 该函数调用过后，需要调用wait_cients_connect_to_server来确保
		TITIC_SDK_API reconnect_to_server();

		/// \brief 重新链接到服务端
		/// \param client_id 客户端id
		/// \note 该函数调用过后，需要调用wait_cients_connect_to_server来确保
		TITIC_SDK_API reconnect_to_server_by_id(int client_id);

		/// \brief 获取链接状态
		/// \param connected 1 正常 0 异常
		/// \param state_code 链接状态码
		/// <note>
		///		控制通道  1ull << 0
		///		数据通道  1ull << 1
		///		通告通道  1ull << 2
		///		链接状态码 = 控制通道 | 数据通道 | 通告通道
		/// </note>
		TITIC_SDK_API get_connect_state(uint8_t* connected, uint64_t* state_code);

		/// \brief 获取链接状态
		/// \param client_id 客户端id
		/// \param connected 1 正常 0 异常
		/// \param state_code 链接状态码
		/// <note>
		///		控制通道  1ull << 0
		///		数据通道  1ull << 1
		///		通告通道  1ull << 2
		///		链接状态码 = 控制通道 | 数据通道 | 通告通道
		/// </note>
		TITIC_SDK_API get_connect_state_by_id(int client_id, uint8_t* connected, uint64_t* state_code);

		/// \brief 指定之间内确认是否连接上服务器
		/// \param seconds 最长等待时间,单位秒
		/// \param connected 1代表成功连接，0 代表未能成功连接上服务器
		/// \return RET_ERR_SUCCESS 成功 GC_ERR_ERROR失败
		/// \note 非线程安全函数 
		TITIC_SDK_API wait_client_connect_server(uint8_t seconds,uint8_t * connected);

		/// \brief 指定之间内确认是否连接上服务器
		/// \param client_id 客户端id
		/// \param seconds 最长等待时间,单位秒
		/// \param connected 1代表成功连接，0 代表未能成功连接上服务器
		/// \return RET_ERR_SUCCESS 成功 GC_ERR_ERROR失败
		/// \note 非线程安全函数 
		TITIC_SDK_API wait_connected(int client_id, uint8_t seconds, uint8_t* connected);

		/// \brief 尝试获取影响数据
		/// \param client_id 客户端id
		/// \param usecs 最长等待时间，单位微妙, 0则立刻返回，负数则无限期阻塞等待
		/// \param buf 数据buffer指针
		/// \param buf_size 数据buffer尺寸
		/// \return RET_ERR_SUCCESS 成功 GC_ERR_ERROR失败
		/// \note 线程安全
		///  调用free_data_memory来释放内存
		TITIC_SDK_API try_get_image_data_by_id(int client_id, int32_t usecs, char** buf, size_t* buf_size);

		/// \brief 尝试获取轮廓数据
		/// \param usecs 最长等待时间，单位微妙, 0则立刻返回，负数则无限期阻塞等待
		/// \param buf 数据buffer指针
		/// \param buf_size 数据buffer尺寸
		/// \return RET_ERR_SUCCESS 成功 GC_ERR_ERROR失败
		/// \note 线程安全
		///  调用free_data_memory来释放内存
		TITIC_SDK_API try_get_profile_data(int32_t usecs, char** buf, size_t* buf_size);

		/// \brief 尝试获取轮廓数据
		/// \param client_id 客户端id
		/// \param usecs 最长等待时间，单位微妙, 0则立刻返回，负数则无限期阻塞等待
		/// \param buf 数据buffer指针
		/// \param buf_size 数据buffer尺寸
		/// \return RET_ERR_SUCCESS 成功 GC_ERR_ERROR失败
		/// \note 线程安全
		///  调用free_data_memory来释放内存
		TITIC_SDK_API try_get_profile_data_by_id(int client_id, int32_t usecs, char** buf, size_t* buf_size);

		/// \brief 是否是轮廓中的无效点
		/// \param value 指定的轮廓坐标值
		/// \param result 1 代表是无效值，0 代表是有效值
		/// \return RET_ERR_SUCCESS 成功 GC_ERR_ERROR失败
		/// \note 线程安全
		TITIC_SDK_API is_invalid_value_in_profile(double value,uint8_t * result);


		/// \brief 尝试获取影像数据
		/// \param usecs 最长等待时间，单位微妙 , 0则立刻返回，负数则无限期阻塞等待
		/// \param buf 数据buffer指针
		/// \param buf_size 数据buffer尺寸
		/// \return RET_ERR_SUCCESS 成功 GC_ERR_ERROR失败
		/// \note 线程安全
		///  调用free_data_memory来释放内存
		TITIC_SDK_API try_get_point_cloud_data(int32_t usecs, char** buf, size_t* buf_size);

		/// \brief 尝试获取影像数据
		/// \param client_id 客户端id
		/// \param usecs 最长等待时间，单位微妙 , 0则立刻返回，负数则无限期阻塞等待
		/// \param buf 数据buffer指针
		/// \param buf_size 数据buffer尺寸
		/// \return RET_ERR_SUCCESS 成功 GC_ERR_ERROR失败
		/// \note 线程安全
		///  调用free_data_memory来释放内存
		TITIC_SDK_API try_get_point_cloud_data_by_id(int client_id, int32_t usecs, char** buf, size_t* buf_size);


		/// \brief 是否是点云中的无效值
		/// \param value  uint16_t类型数值
		/// \param result 1 代表是无效值，0 代表是有效值
		/// \return RET_ERR_SUCCESS 成功 GC_ERR_ERROR失败
		/// \note 线程安全
		TITIC_SDK_API is_invalid_uint16_t_value_in_point_cloud(uint16_t value, uint8_t* result);

		/// \brief 是否是点云中的无效值
		/// \param value 指定数值
		/// \param result 1 代表是无效值，0 代表是有效值
		/// \return RET_ERR_SUCCESS 成功 GC_ERR_ERROR失败
		/// \note 线程安全
		TITIC_SDK_API is_invalid_double_value_in_point_cloud(double value, uint8_t* result);


		/// \brief 尝试获取测量工具输出的BlockData
		/// \param usecs 最长等待时间，单位微妙
		/// \param buf 数据buffer指针
		/// \param buf_size 数据buffer尺寸
		/// \return RET_ERR_SUCCESS 成功 GC_ERR_ERROR失败
		/// \note 线程安全
		///  调用free_data_memory来释放内存
		TITIC_SDK_API try_get_tools_block_data(uint32_t usecs, char** buf, size_t* buf_size);

		/// \brief 尝试获取测量工具输出的BlockData
		/// \param client_id 客户端id
		/// \param usecs 最长等待时间，单位微妙
		/// \param buf 数据buffer指针
		/// \param buf_size 数据buffer尺寸
		/// \return RET_ERR_SUCCESS 成功 GC_ERR_ERROR失败
		/// \note 线程安全
		///  调用free_data_memory来释放内存
		TITIC_SDK_API try_get_tools_block_data_by_id(int client_id, uint32_t usecs, char** buf, size_t* buf_size);

		/// \brief 释放数据内存
		/// \return RET_ERR_SUCCESS 成功 GC_ERR_ERROR失败
		TITIC_SDK_API free_data_memory(char* buf);


		/// \brief 切换作业
		/// \param job_index 作业索引值
		/// \return RET_ERR_SUCCESS 成功 GC_ERR_ERROR失败
		TITIC_SDK_API switch_job_by_index(size_t job_index);

		/// \brief 切换作业
		/// \param client_id 客户端id
		/// \param job_index 作业索引值
		/// \return RET_ERR_SUCCESS 成功 GC_ERR_ERROR失败
		TITIC_SDK_API switch_job_by_index_by_id(int client_id, size_t job_index);

		/// \brief 执行一次软件触发
		/// \param client_id 客户端id
		/// \param job_index 作业索引值
		/// \return RET_ERR_SUCCESS 成功 GC_ERR_ERROR失败
		TITIC_SDK_API exc_soft_trigger_by_id(int client_id);

		/// \brief 点云长度设置		
		/// \return RET_ERR_SUCCESS 成功 GC_ERR_ERROR失败
		TITIC_SDK_API set_point_cloud_length(double pc_len);

		/// \brief 点云长度设置		
		/// \param client_id 客户端id
		/// \return RET_ERR_SUCCESS 成功 GC_ERR_ERROR失败
		TITIC_SDK_API set_point_cloud_length_by_id(int client_id, double pc_len);

		/// \brief 外部触发设置		
		/// \param enable  1使能 0不使能			   
		/// \return RET_ERR_SUCCESS 成功 GC_ERR_ERROR失败
		TITIC_SDK_API set_ext_trigger(int enable);

		/// \brief 外部触发设置		
		/// \param client_id 客户端id
		/// \param enable  1使能 0不使能			   
		/// \return RET_ERR_SUCCESS 成功 GC_ERR_ERROR失败
		TITIC_SDK_API set_ext_trigger_by_id(int client_id, int enable);

		/// \brief 扫描模式设置		
		/// \param scan_mode 扫描模式 0 影像模式 1 轮廓模式 2 点云模式
		/// \return RET_ERR_SUCCESS 成功 GC_ERR_ERROR失败
		TITIC_SDK_API set_scan_mode(int scan_mode);

		/// \brief 扫描模式设置		
		/// \param client_id 客户端id
		/// \param scan_mode 扫描模式 0 影像模式 1 轮廓模式 2 点云模式
		/// \return RET_ERR_SUCCESS 成功 GC_ERR_ERROR失败
		TITIC_SDK_API set_scan_mode_by_id(int client_id, int scan_mode);

		/// \brief 扫描fps设置		
		/// \return RET_ERR_SUCCESS 成功 GC_ERR_ERROR失败
		TITIC_SDK_API set_scan_fps(float scan_fps);

		/// \brief 扫描fps设置		
		/// \param client_id 客户端id
		/// \return RET_ERR_SUCCESS 成功 GC_ERR_ERROR失败
		TITIC_SDK_API set_scan_fps_by_id(int client_id, float scan_fps);

		/// \brief 扫描模式设置		
		/// \param trigger_source 触发源 0 时间触发，1 编码器触发 ，2 外部触发 , 3 软件触发 		   
		/// \return RET_ERR_SUCCESS 成功 GC_ERR_ERROR失败
		TITIC_SDK_API set_trigger_source(int trigger_source);

		/// \brief 扫描模式设置		
		/// \param client_id 客户端id
		/// \param trigger_source 触发源 0 时间触发，1 编码器触发 ，2 外部触发 , 3 软件触发 		   
		/// \return RET_ERR_SUCCESS 成功 GC_ERR_ERROR失败
		TITIC_SDK_API set_trigger_source_by_id(int client_id, int trigger_source);

		/// \brief roi设置
		/// \param client_id 客户端id
		/// \param type 3:保存 4:重置
		/// \param range_x x范围
		/// \param range_z z范围
		/// \param start_x x起点
		/// \param start_z z起点
		/// \return RET_ERR_SUCCESS 成功 GC_ERR_ERROR失败
		TITIC_SDK_API set_scan_roi_by_id(int client_id, int type, double range_x, double range_z, double start_x, double start_z);

		/// \breif 尝试确认指定类型的命令在指定时间内是否已经返回
		/// \param cmd_type  命令类型			   
		/// \param result 是否成功
		/// \param timeout_usecs   微妙， 0则立刻返回，负数则无限期阻塞等待		
		/// \return RET_ERR_SUCCESS 成功 GC_ERR_ERROR失败
		TITIC_SDK_API try_get_cmd_exc_notify_state(uint32_t cmd_type, uint8_t* result, int64_t timeout_usecs);

		/// \breif 尝试确认指定类型的命令在指定时间内是否已经返回
		/// \param client_id 客户端id
		/// \param cmd_type  命令类型			   
		/// \param result 是否成功
		/// \param timeout_usecs   微妙， 0则立刻返回，负数则无限期阻塞等待		
		/// \return RET_ERR_SUCCESS 成功 GC_ERR_ERROR失败
		TITIC_SDK_API try_get_cmd_exc_notify_state_by_id(int client_id, uint32_t cmd_type, uint8_t* result, int64_t timeout_usecs);

		/// \brief 启动扫描		
		/// \return RET_ERR_SUCCESS 成功 GC_ERR_ERROR失败
		/// \note 线程安全
		/// \note 执行过命令之后，需要调用try_get_cmd_exc_notify_state来确认传感器已经成功执行完命令了
		TITIC_SDK_API start_scan();

		/// \brief 启动扫描		
		/// \param client_id 客户端id
		/// \return RET_ERR_SUCCESS 成功 GC_ERR_ERROR失败
		/// \note 线程安全
		/// \note 执行过命令之后，需要调用try_get_cmd_exc_notify_state来确认传感器已经成功执行完命令了
		TITIC_SDK_API start_scan_by_id(int client_id);

		/// \brief 结束扫描
		/// \return RET_ERR_SUCCESS 成功 GC_ERR_ERROR失败
		/// \note 线程安全 执行过命令之后，需要调用try_get_cmd_exc_notify_state来确认传感器已经成功执行完命令了
		TITIC_SDK_API stop_scan();

		/// \brief 结束扫描
		/// \param client_id 客户端id
		/// \return RET_ERR_SUCCESS 成功 GC_ERR_ERROR失败
		/// \note 线程安全 执行过命令之后，需要调用try_get_cmd_exc_notify_state来确认传感器已经成功执行完命令了
		TITIC_SDK_API stop_scan_by_id(int client_id);


		// \brie 启动帧周期扫描		
		/// \return RET_ERR_SUCCESS 成功 GC_ERR_ERROR失败
		/// \note 线程安全
		/// \note 执行过命令之后，需要调用try_get_cmd_exc_notify_state来确认传感器已经成功执行完命令了
		TITIC_SDK_API frame_period_start();

		// \brie 启动帧周期扫描		
		/// \param client_id 客户端id
		/// \return RET_ERR_SUCCESS 成功 GC_ERR_ERROR失败
		/// \note 线程安全
		/// \note 执行过命令之后，需要调用try_get_cmd_exc_notify_state来确认传感器已经成功执行完命令了
		TITIC_SDK_API frame_period_start_by_id(int client_id);

		/// \brief 结束帧周期扫描
		/// \return RET_ERR_SUCCESS 成功 GC_ERR_ERROR失败
		/// \note 线程安全 执行过命令之后，需要调用try_get_cmd_exc_notify_state来确认传感器已经成功执行完命令了
		TITIC_SDK_API frame_period_end();

		/// \brief 结束帧周期扫描
		/// \param client_id 客户端id
		/// \return RET_ERR_SUCCESS 成功 GC_ERR_ERROR失败
		/// \note 线程安全 执行过命令之后，需要调用try_get_cmd_exc_notify_state来确认传感器已经成功执行完命令了
		TITIC_SDK_API frame_period_end_by_id(int client_id);

		/// \brief 重启传感器
		/// \param client_id 客户端id
		/// \return RET_ERR_SUCCESS 成功 GC_ERR_ERROR失败
		/// \note 线程安全
		TITIC_SDK_API reboot_sensor_by_id(int client_id);

		/// \brief 设置曝光值
		/// \param client_id 客户端id
		/// \param exposure_value 曝光值
		/// \return RET_ERR_SUCCESS 成功 GC_ERR_ERROR失败
		/// \note 线程安全
		TITIC_SDK_API set_camera_exposure_by_id(int client_id, uint32_t exposure_value);

		/// \brief 设置激光器状态
		/// \param client_id 客户端id
		/// \param laser_state 激光器状态
		/// \return RET_ERR_SUCCESS 成功 GC_ERR_ERROR失败
		/// \note 线程安全
		TITIC_SDK_API set_laser_state_by_id(int client_id, uint8_t laser_state);

		/// \brief 触发IO电平输出
		/// \param client_id 客户端id
		/// \param io_channel io电平 
		/// \return RET_ERR_SUCCESS 成功 GC_ERR_ERROR失败
		/// \note 线程安全
		TITIC_SDK_API trigger_io_level_signal_by_id(int client_id, uint8_t io_channel);

		/// \brief 反初始化软件控制以及数据接口客户端		
		/// \return RET_ERR_SUCCESS 成功 GC_ERR_ERROR失败
		/// \note 非线程安全函数
		TITIC_SDK_API un_init_soft_control_and_data_rec_client();

		/// \brief 移除客户端
		/// \param client_id 客户端id
		/// \return RET_ERR_SUCCESS 成功 GC_ERR_ERROR失败
		/// \note 非线程安全函数
		TITIC_SDK_API remove_client(int client_id);

		/// \brief 移除全部客户端
		/// \return RET_ERR_SUCCESS 成功 GC_ERR_ERROR失败
		/// \note 非线程安全函数
		TITIC_SDK_API clear_clients();

#ifdef __cplusplus
	}
}
#endif

#endif