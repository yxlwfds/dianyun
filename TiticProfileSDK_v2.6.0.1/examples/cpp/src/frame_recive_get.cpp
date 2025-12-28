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
#include <chrono>

struct Vec3d {
	titic::RealType x;
	titic::RealType y;
	titic::RealType z;
};
static void ConverPointCloudPoints(titic::SFramePointCloudPtr src_pc, std::vector<Vec3d>& out_value) {
	if (src_pc->uniform_vertex_16bit_.size() > 0) {
		std::vector<titic::RealType> convertedZ;
		size_t vertexSize = src_pc->uniform_vertex_16bit_.size();

		convertedZ.resize(vertexSize, titic::PcInvalidValue::InvalidFloatPoint);
		for (size_t i = 0; i < convertedZ.size(); i++) {
			auto z16 = src_pc->uniform_vertex_16bit_[i];
			if (std::abs(z16) > 30000) {
				continue;
			}
			auto z = src_pc->resolution_z_ * z16 + src_pc->trans_z_;
			convertedZ[i] = static_cast<titic::RealType>(z);
		}

		out_value.reserve(vertexSize);
		const titic::RealType xStep = src_pc->resolution_x_;
		const titic::RealType yStep = src_pc->resolution_y_;

		for (size_t index = 0; index < vertexSize; ++index) {

			const size_t rowIndex = index / src_pc->cols_;
			const size_t cloIndex = index % src_pc->cols_;
			Vec3d tempValue{
				src_pc->sample_begin_x_ + cloIndex * xStep,
				src_pc->sample_begin_y_ + rowIndex * yStep,
				convertedZ[index]
			};
			out_value.emplace_back(tempValue);
		}
	}
	else {
		size_t vertexSize = src_pc->uniform_vertex_real_.size();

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
}

int main(int argc, char* argv[]) {

	using namespace titic;

	std::string version = get_version();
	std::cout << "sdk version: " << version.c_str() << std::endl;

	std::string sensorIpAddress{ "127.0.0.1" };
	if (argc >= 2) {
		sensorIpAddress = argv[1];
	}

	int getType = 1;
	if (argc >= 3) {
		getType = std::stoi(argv[2]);
	}
	std::string dataType;
	if (getType == 0)
		dataType = "image";
	else if (getType == 1)
		dataType = "profile";
	else if (getType == 2)
		dataType = "point cloud";

	std::cout << "sensor ip address:\t" << sensorIpAddress << " \tget type:\t" << dataType << std::endl;
	titic::SdkSoftControlAndDataReciveClient client{ sensorIpAddress.c_str() };

	client.init_client();

	auto waitResult = client.wait_cients_connect_to_server(5);
	std::cout << "connect state:\t" << waitResult.first << "\t connect state value:\t" << waitResult.second << std::endl;

	// 启动轮廓仪扫描
	client.start_scan();
	bool start_result = client.try_get_cmd_exc_notify_state(titic::SdkSoftControlAndDataReciveClient::ECmdExcType::SCAN_STATE_CONTROL, 6 * 1000 * 1000);
	std::cout << "start scan result : " << (start_result ? "success" : "failed");

	uint64_t loopCount{ 0 };
	while (true) {
		if (getType == 0) {
			// 等待 200ms 该值为测试值
			constexpr std::int64_t waitTime{ 1000 * 200 };
			auto result = client.try_get_image(waitTime);
			if (result.first) {
				std::cout << "image frame size:\t" << result.second.size() << std::endl;
			}
		}
		else if (getType == 1) {
			// 等待 200ms 该值为测试值
			constexpr std::int64_t waitTime{ 1000 * 200 };
			auto result = client.try_get_prifile(waitTime);
			if (result.first) {
				std::cout << "profile frame size:\t" << result.second.size() << "count:" << loopCount << std::endl;
				for (size_t i = 0; i < result.second.size(); i++) {
					std::vector<ProfileLine>& top_line = result.second[i]->top_line_;
					std::cout << "top line size:" << top_line.size() << std::endl;
					for (size_t j = 0; j < top_line.size(); j++) {
						std::vector<ProfilePoint>& points = top_line[j].line_;
						for (size_t m = 0; m < points.size(); m++) {
							ProfilePoint& point = points[m];
							if (!point.is_invalid_value(point.z)) {
								std::cout << "is valid:" << (point.is_invalid_value(point.z) ? "invalid" : "valid") <<
									"  x:" << point.x <<
									"  z:" << point.z <<
									std::endl;
								// 只打印一条数据
								break;
							}
						}
					}
				}
			}
		}
		else if (getType == 2) {
			// 等待 6s 该值为测试值
			constexpr std::int64_t waitTime{ 6 * 1000 * 1000 };
			auto result = client.try_get_point_cloud(waitTime);
			if (result.first) {
				std::cout << "point cloud frame size:\t" << result.second.size() << std::endl;

				std::vector<Vec3d> allPoints;
				for (size_t i = 0; i < result.second.size(); i++) {
					ConverPointCloudPoints(result.second[i], allPoints);
					for (size_t j = 0; j < allPoints.size(); j++) {
						std::cout <<
							" x: " << allPoints[j].x <<
							" y: " << allPoints[j].y <<
							" z: " << allPoints[j].z <<
							std::endl;
					}
				}
			}
		}

		loopCount++;
	}

	client.unit_client();
}
