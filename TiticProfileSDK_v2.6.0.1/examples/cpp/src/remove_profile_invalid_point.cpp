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
#include <atomic>


class FrameCallbackPrint final : public titic::IFrameCallbackInterface {

public:
    /// \copydoc titic::IFrameCallbackInterface::frame_trigger  
    virtual void frame_trigger(titic::SFrameProfilePtr frame_ptr) override;

    /// \copydoc titic::IFrameCallbackInterface::frame_trigger  
    virtual void frame_trigger(titic::SFramePointCloudPtr frame_ptr) override;

    /// \copydoc  titic::IFrameCallbackInterface::frame_trigger   
    virtual void frame_trigger(titic::SFrameImagePtr frame_ptr) override;

	/// \copydoc  titic::IFrameCallbackInterface::frame_trigger   
	virtual void frame_trigger(titic::SToolsBlockDataListPtr frame_ptr) override;
private:
    std::atomic<uint64_t> rec_count_{ 0 };
};


int main(int argc, char* argv[]) {
    using namespace titic;
    SdkDataClient::DataClientOptions opts;
    opts.server_address_ = "127.0.0.1";
    opts.server_port_ = 10062;
	opts.point_cloud_opt_ = SdkDataClient::DataClientOptions::EPointCloudConfigOpt::GEN_MESH_FACE_INFO;	
    opts.frame_cb_ = std::make_shared<FrameCallbackPrint>();
    if (argc >= 2) {        
        opts.server_address_ = argv[1];          
    }
    if (argc == 3) {
        opts.server_port_ = static_cast<unsigned short>(std::atoi(argv[2]));
    }

    std::cout << "server ip address:\t" << opts.server_address_ << ":\t port:\t" << opts.server_port_ << std::endl;
    SdkDataClient client(opts);
    client.init_client();
    client.run_client();
    while (true){
        std::this_thread::sleep_for(std::chrono::seconds(10000));
    }
    client.unit_client();
    return 0;
}


/// \brief 定义用于显示的点集合
using PointForShowType = std::vector<std::pair<titic::RealType, titic::RealType>>;

/// \brief 移除轮廓中的无效点
/// \param[in] src_profile_line	 原始轮廓线
/// \param[out] des_profile_line 移除无效点后的点集合 -- 可以用于渲染显示
static void remove_invalid_point(const titic::ProfileLine & src_profile_line,
	PointForShowType& des_profile_line) {
	
	bool isInValidPoint{ true };
	for (const auto& ref : src_profile_line.line_) {
		// 通过判断z坐标是否无效，来决定整个点是否是无效的
		isInValidPoint =  titic::ProfilePoint::is_invalid_value(ref.z);
		if (!isInValidPoint) {
			des_profile_line.push_back(
				std::make_pair(ref.x, ref.z)
			);			
		}
	}
	
}


void FrameCallbackPrint::frame_trigger(titic::SFrameProfilePtr frame_ptr) {
	
	std::cout << "Profile:\t" << rec_count_++ << "\t" << frame_ptr->frame_id_ << std::endl;
	do{
		// 以单传感器为例，此处只考虑上轮廓
		bool isOk = frame_ptr->top_line_.size() > 0;
		if (!isOk) {
			break;
		}
		isOk = frame_ptr->top_line_[0].line_.size() > 0;
		if (!isOk) {
			break;
		}
		// 用于显示的点集合
		PointForShowType toShowPoints;
		remove_invalid_point(frame_ptr->top_line_[0], toShowPoints);

		// 	toShowPoints 中已经不包含无效点了，可以直接放到渲染引擎中来显示
		std::cout << "valid point count:\t" << toShowPoints.size() << std::endl;		

	} while (false);
    
}

void FrameCallbackPrint::frame_trigger(titic::SFramePointCloudPtr frame_ptr) {
    std::cout <<"PointCloud:\t" << rec_count_++ << "\t" << frame_ptr->cols_ << std::endl;
}


void FrameCallbackPrint::frame_trigger(titic::SFrameImagePtr frame_ptr) {
    std::cout << "Image:\t" << rec_count_++ << "\t" << frame_ptr->image_width_ << std::endl;
}

void FrameCallbackPrint::frame_trigger(titic::SToolsBlockDataListPtr frame_ptr) {
	std::cout << "BlockData frame index:\t" << frame_ptr->frame_id_ << std::endl;
}


