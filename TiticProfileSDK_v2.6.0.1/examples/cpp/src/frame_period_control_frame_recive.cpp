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

#include <SdkExport.h>
#include <iostream>
#include <thread>
#include <cassert>
#include <chrono>

using Vec3d = std::tuple<titic::RealType, titic::RealType, titic::RealType>;
static void ConverPointCloudPoints(titic::SFramePointCloudPtr src_pc,std::vector<Vec3d> & out_value) {
	
	const size_t vertexSize = src_pc->uniform_vertex_real_.size();
	out_value.reserve(vertexSize);
	const titic::RealType xStep = src_pc->resolution_x_;
	const titic::RealType yStep = src_pc->resolution_y_;

	for (size_t index = 0; index < vertexSize; ++index) {

		const size_t rowIndex = index / src_pc->cols_;
		const size_t cloIndex = index % src_pc->cols_;
		Vec3d tempValue{
			src_pc->sample_begin_x_ + cloIndex * xStep,
			src_pc->sample_begin_y_ + rowIndex * yStep,
			src_pc->uniform_vertex_real_[index]
		};
		out_value.emplace_back(tempValue);
	}

}

struct TimeGuard {

public:
	enum class ETimeUnitType : uint8_t {
		// 毫秒
		Ms,
		// 秒
		S
	};
public:
	TimeGuard(const std::string& prefix, ETimeUnitType type = ETimeUnitType::S)
		:tut_(type)
		, show_pre_fix_(prefix) {

		start_ = std::chrono::steady_clock::now();
	}
	~TimeGuard() {
		using namespace std::literals;
		const auto end = std::chrono::steady_clock::now();
		std::cout << "["
			<< show_pre_fix_
			<< "]"
			<< "\ttaks "
			<< (end - start_) / (tut_ == ETimeUnitType::S ? 1s : 1ms) 
			<< (tut_ == ETimeUnitType::S ? "s" : "ms")
			<< std::endl;
	}
private:
	std::chrono::time_point<std::chrono::steady_clock> start_;
	std::string show_pre_fix_;
	ETimeUnitType tut_{ ETimeUnitType::S };
};



int main(int argc, char* argv[]) {

	using namespace titic;


	std::string sensorIpAddress{ "127.0.0.1" };
	if (argc >= 2) {
		sensorIpAddress = argv[1];
	}	
	std::cout << "sensor ip address:\t" << sensorIpAddress << std::endl;
	SdkSoftControlAndDataReciveClient client{ sensorIpAddress.c_str() };

	client.init_client();


	{
		TimeGuard tg("wait_cients_connect_to_server");
		auto waitResult = client.wait_cients_connect_to_server(5);
		std::cout << "connect state:\t" << waitResult.first << "\t connect state value:\t" << waitResult.second << std::endl;				
	}

	uint64_t loopCount{ 0 };
	uint64_t failedCount{ 0 };
	while (loopCount < 10) {

		++loopCount;
		
		// 开始点云扫描帧周期
		client.frame_period_start();
		// 等待命令执行返回
		{
			TimeGuard tg("try_get_cmd_exc_notify_state CMD_FRAME_PERIOD_CONTROL",TimeGuard::ETimeUnitType::Ms);
			bool result = client.try_get_cmd_exc_notify_state(SdkSoftControlAndDataReciveClient::ECmdExcType::CMD_FRAME_PERIOD_CONTROL,
				4 * 1000 * 1000);
			if (!result) {
				++failedCount;
			}
		}
		// 2s扫描时间
		std::this_thread::sleep_for(std::chrono::seconds(2));
		// 结束点云扫描帧周期
		client.frame_period_end();
		// 等待命令执行返回
		{
			TimeGuard tg("try_get_cmd_exc_notify_state CMD_FRAME_PERIOD_CONTROL",TimeGuard::ETimeUnitType::Ms);
			bool result = client.try_get_cmd_exc_notify_state(SdkSoftControlAndDataReciveClient::ECmdExcType::CMD_FRAME_PERIOD_CONTROL, 
				4 * 1000 * 1000);
			if (!result) {
				++failedCount;
			}
		}

		{
			auto ShowRecData = [&client]()->bool {

				bool retResult{ false };
				TimeGuard tg("try_get_point_cloud", TimeGuard::ETimeUnitType::Ms);
				// 等待6s接收点云
				constexpr std::int64_t waitTime{ 1000 * 1000 * 6 };
				auto result = client.try_get_point_cloud(waitTime);
				if (result.first) {
					std::cout << "\n-------------------Begin---------------------" << std::endl;
					std::cout << "point cloud count:\t" << result.second.size() << std::endl;
					for (size_t index = 0; index < result.second.size(); ++index) {
						std::cout << "index:\t" << index
							<< "\t rows:\t" << result.second[index]->rows_
							<< "\t clos:\t" << result.second[index]->cols_
							<< std::endl;
					}
					std::cout << "-------------------End---------------------" << std::endl;
					retResult = true;
				}
				else {
					retResult = false;
				}
				return retResult;
			};
			auto recResult = ShowRecData();
			if(!recResult){

				std::cout << "fist time call :\t" << "try_get_point_cloud failed, try again" << std::endl;

				recResult = ShowRecData();
				// 如果在此获取依然失败
				if (!recResult) {
					// 重新连接到服务端
					client.reconnect_to_server();
					{
						TimeGuard tg("wait_cients_connect_to_server");
						auto waitResult = client.wait_cients_connect_to_server(5);
						std::cout << "connect state:\t" << waitResult.first << "\t connect state value:\t" << waitResult.second << std::endl;
					}

				}
			}
		}

		std::cout << "\nloop count:\t" << loopCount << "\tfailed count\t" << failedCount << std::endl;
	}

	client.unit_client();

}

