package main

import (
	"encoding/json"
	"fmt"
	"log"

	"github.com/hyperledger/fabric-contract-api-go/v2/contractapi"
)

// SubmitRequestContract implements the chaincode for submitting transportation requests
type SubmitRequestContract struct {
	contractapi.Contract
}

// TransportRequest represents a transportation request
type TransportRequest struct {
	ID                 string `json:"id"`
	ItemToSend         string `json:"itemToSend"`
	Source             string `json:"source"`
	Destination        string `json:"destination"`
	Priority           string `json:"priority"`
	LastDateOfDespatch string `json:"lastDateOfDespatch"`
	Status             string `json:"status"`
	VehiclesRequired   string `json:"vehiclesRequired"`
	RequestedBy        string `json:"requestedBy"` // Organization that submitted the request
}

// SubmitTransportRequest allows Org1 and Org2 to submit transportation requests
func (s *SubmitRequestContract) SubmitTransportRequest(ctx contractapi.TransactionContextInterface, id string, itemToSend string, source string, destination string, priority string, lastDateOfDespatch string, vehiclesRequired string) error {

	// Get the MSP ID of the submitter
	mspID, err := ctx.GetClientIdentity().GetMSPID()
	if err != nil {
		return fmt.Errorf("failed to get MSP ID: %s", err.Error())
	}

	// Only allow Org1MSP and Org2MSP to submit requests
	if mspID != "Org1MSP" && mspID != "Org2MSP" {
		return fmt.Errorf("organization %s is not authorized to submit requests. Only Org1MSP and Org2MSP can submit requests", mspID)
	}

	// Check if request with this ID already exists
	existingRequest, err := ctx.GetStub().GetState(id)
	if err != nil {
		return fmt.Errorf("failed to read from world state: %s", err.Error())
	}
	if existingRequest != nil {
		return fmt.Errorf("transport request %s already exists", id)
	}

	// Create the request with status set to PENDING
	request := TransportRequest{
		ID:                 id,
		ItemToSend:         itemToSend,
		Source:             source,
		Destination:        destination,
		Priority:           priority,
		LastDateOfDespatch: lastDateOfDespatch,
		Status:             "PENDING", // Always set to PENDING
		VehiclesRequired:   vehiclesRequired,
		RequestedBy:        mspID,
	}

	requestJSON, err := json.Marshal(request)
	if err != nil {
		return err
	}

	// Save to ledger
	err = ctx.GetStub().PutState(request.ID, requestJSON)
	if err != nil {
		return fmt.Errorf("failed to submit request: %s", err.Error())
	}

	return nil
}

// GetTransportRequest retrieves a transport request by ID
func (s *SubmitRequestContract) GetTransportRequest(ctx contractapi.TransactionContextInterface, id string) (*TransportRequest, error) {
	requestJSON, err := ctx.GetStub().GetState(id)
	if err != nil {
		return nil, fmt.Errorf("failed to read from world state: %s", err.Error())
	}
	if requestJSON == nil {
		return nil, fmt.Errorf("transport request %s does not exist", id)
	}

	var request TransportRequest
	err = json.Unmarshal(requestJSON, &request)
	if err != nil {
		return nil, err
	}

	return &request, nil
}

// GetAllTransportRequests returns all transport requests
func (s *SubmitRequestContract) GetAllTransportRequests(ctx contractapi.TransactionContextInterface) ([]*TransportRequest, error) {
	resultsIterator, err := ctx.GetStub().GetStateByRange("", "")
	if err != nil {
		return nil, err
	}
	defer resultsIterator.Close()

	var requests []*TransportRequest
	for resultsIterator.HasNext() {
		queryResponse, err := resultsIterator.Next()
		if err != nil {
			return nil, err
		}

		var request TransportRequest
		err = json.Unmarshal(queryResponse.Value, &request)
		if err != nil {
			return nil, err
		}
		requests = append(requests, &request)
	}

	return requests, nil
}

// GetRequestsByOrganization returns all requests submitted by a specific organization
func (s *SubmitRequestContract) GetRequestsByOrganization(ctx contractapi.TransactionContextInterface, orgMSP string) ([]*TransportRequest, error) {
	resultsIterator, err := ctx.GetStub().GetStateByRange("", "")
	if err != nil {
		return nil, err
	}
	defer resultsIterator.Close()

	var requests []*TransportRequest
	for resultsIterator.HasNext() {
		queryResponse, err := resultsIterator.Next()
		if err != nil {
			return nil, err
		}

		var request TransportRequest
		err = json.Unmarshal(queryResponse.Value, &request)
		if err != nil {
			return nil, err
		}

		if request.RequestedBy == orgMSP {
			requests = append(requests, &request)
		}
	}

	return requests, nil
}

// GetMyRequests returns all requests submitted by the calling organization
func (s *SubmitRequestContract) GetMyRequests(ctx contractapi.TransactionContextInterface) ([]*TransportRequest, error) {
	// Get the MSP ID of the caller
	mspID, err := ctx.GetClientIdentity().GetMSPID()
	if err != nil {
		return nil, fmt.Errorf("failed to get MSP ID: %s", err.Error())
	}

	return s.GetRequestsByOrganization(ctx, mspID)
}

// UpdateRequestStatus allows updating the status of a request (for Org3 and Org4)
func (s *SubmitRequestContract) UpdateRequestStatus(ctx contractapi.TransactionContextInterface, id string, newStatus string) error {
	// Get the MSP ID of the caller
	mspID, err := ctx.GetClientIdentity().GetMSPID()
	if err != nil {
		return fmt.Errorf("failed to get MSP ID: %s", err.Error())
	}

	// Only allow Org3MSP and Org4MSP to update status
	if mspID != "Org3MSP" && mspID != "Org4MSP" {
		return fmt.Errorf("organization %s is not authorized to update request status. Only Org3MSP and Org4MSP can update status", mspID)
	}

	// Get the existing request
	requestJSON, err := ctx.GetStub().GetState(id)
	if err != nil {
		return fmt.Errorf("failed to read from world state: %s", err.Error())
	}
	if requestJSON == nil {
		return fmt.Errorf("transport request %s does not exist", id)
	}

	var request TransportRequest
	err = json.Unmarshal(requestJSON, &request)
	if err != nil {
		return err
	}

	// Update the status
	request.Status = newStatus

	updatedRequestJSON, err := json.Marshal(request)
	if err != nil {
		return err
	}

	return ctx.GetStub().PutState(request.ID, updatedRequestJSON)
}

// DeleteRequest allows deleting a request (only by the organization that created it)
func (s *SubmitRequestContract) DeleteRequest(ctx contractapi.TransactionContextInterface, id string) error {
	// Get the MSP ID of the caller
	mspID, err := ctx.GetClientIdentity().GetMSPID()
	if err != nil {
		return fmt.Errorf("failed to get MSP ID: %s", err.Error())
	}

	// Get the existing request
	requestJSON, err := ctx.GetStub().GetState(id)
	if err != nil {
		return fmt.Errorf("failed to read from world state: %s", err.Error())
	}
	if requestJSON == nil {
		return fmt.Errorf("transport request %s does not exist", id)
	}

	var request TransportRequest
	err = json.Unmarshal(requestJSON, &request)
	if err != nil {
		return err
	}

	// Only allow the organization that created the request to delete it
	if request.RequestedBy != mspID {
		return fmt.Errorf("only the organization that created the request (%s) can delete it", request.RequestedBy)
	}

	return ctx.GetStub().DelState(id)
}

func main() {
	chaincode, err := contractapi.NewChaincode(&SubmitRequestContract{})
	if err != nil {
		log.Panicf("Error creating submitrequest chaincode: %v", err)
	}

	if err := chaincode.Start(); err != nil {
		log.Panicf("Error starting submitrequest chaincode: %v", err)
	}
}
